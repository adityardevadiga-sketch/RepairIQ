"""MongoDB hybrid integration tests (device_specs, repair_notes, repair_event_log, tag enrichment).
Run from project root: pytest -v test_mongo.py
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import _get_pool
from app import mongo

client = TestClient(app)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def login(role, email, password="demo123"):
    return client.post("/auth/login", json={"role": role, "email": email, "password": password}).json()["token"]


@pytest.fixture(scope="module", autouse=True)
def require_mongo_and_cleanup():
    status = mongo.mongo_status()
    if status["status"] != "ok":
        pytest.skip("MongoDB is not running on MONGO_URL")
    created_requests = []
    created_repairs = []
    yield {"requests": created_requests, "repairs": created_repairs}
    # Cleanup test rows in PostgreSQL and MongoDB
    conn = _get_pool().getconn()
    with conn.cursor() as cur:
        cur.execute("SET LOCAL repairiq.maintenance = 'on'")
        cur.execute("CREATE TEMP TABLE mt AS SELECT request_id FROM repair_requests WHERE device_serial_no LIKE 'SN-MONGO-%'")
        cur.execute("CREATE TEMP TABLE mtr AS SELECT r.repair_id FROM repairs r JOIN diagnoses d ON d.diagnosis_id = r.diagnosis_id WHERE d.request_id IN (SELECT request_id FROM mt)")
        cur.execute("SELECT request_id FROM mt")
        rids = [r[0] for r in cur.fetchall()]
        cur.execute("SELECT repair_id FROM mtr")
        rep_ids = [r[0] for r in cur.fetchall()]
        cur.execute("DELETE FROM feedback WHERE repair_id IN (SELECT repair_id FROM mtr)")
        cur.execute("DELETE FROM warranties WHERE repair_id IN (SELECT repair_id FROM mtr)")
        cur.execute("DELETE FROM repair_parts WHERE repair_id IN (SELECT repair_id FROM mtr)")
        cur.execute("DELETE FROM repairs WHERE repair_id IN (SELECT repair_id FROM mtr)")
        cur.execute("DELETE FROM diagnoses WHERE request_id IN (SELECT request_id FROM mt)")
        cur.execute("DELETE FROM repair_requests WHERE request_id IN (SELECT request_id FROM mt)")
    conn.commit()
    _get_pool().putconn(conn)
    mdb = mongo.get_mongo_db()
    if rids:
        mdb.repair_event_log.delete_many({"request_id": {"$in": rids}})
    if rep_ids:
        mdb.repair_notes.delete_many({"repair_id": {"$in": rep_ids}})


def test_health_reports_mongodb():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["mongodb"]["status"] == "ok"
    assert body["mongodb"]["device_specs"] >= 12
    assert body["mongodb"]["repair_notes"] > 0


def test_device_specs_endpoint():
    s23 = client.get("/device-models/1/specs")
    assert s23.status_code == 200
    d = s23.json()
    assert d["brand"] == "Samsung" and d["model_name"] == "Galaxy S23"
    assert "display" in d["specs"] and d["repairability_notes"]
    assert client.get("/device-models/9999/specs").status_code == 404


def test_diagnostic_tags_aggregation():
    cust = login("customer", "customer@demo.com")
    res = client.get("/analytics/diagnostic-tags", params={"device_model_id": 1, "fault_id": 5}, headers=auth(cust))
    assert res.status_code == 200
    data = res.json()
    assert data["notes_count"] >= 1
    assert len(data["top_tags"]) >= 1
    assert len(data["common_steps"]) >= 1
    assert client.get("/analytics/diagnostic-tags", params={"device_model_id": 9999, "fault_id": 5}, headers=auth(cust)).status_code == 404


def test_hybrid_lifecycle_notes_events_and_idempotency():
    cust = login("customer", "customer@demo.com")
    fix = login("repairer", "fixit@demo.com")
    med = login("repairer", "medic@demo.com")

    # 1. Create request -> logs Submitted event in MongoDB
    req = client.post("/requests", headers=auth(cust), json={
        "device_model_id": 1, "reported_fault_id": 5, "preferred_location_id": 1,
        "device_serial_no": "SN-MONGO-1", "problem_description": "Cracked OLED panel after drop",
    }).json()
    rid = req["request_id"]

    # 2. find_repairers() enriched with MongoDB common_tags
    ranked = client.get(f"/requests/{rid}/repairers", headers=auth(cust)).json()
    assert len(ranked) >= 1
    assert "common_tags" in ranked[0] and len(ranked[0]["common_tags"]) >= 1

    # 3. Select repairer, diagnose, approve, start repair -> events recorded in order
    client.post(f"/requests/{rid}/select-repairer", headers=auth(cust), json={"repairer_id": 1})
    diag = client.post(f"/requests/{rid}/diagnosis", headers=auth(fix), json={
        "diagnosed_fault_id": 5, "estimated_cost": 4100, "findings": "OLED glass shattered",
    }).json()["diagnoses"][-1]["diagnosis_id"]
    client.post(f"/diagnoses/{diag}/decision", headers=auth(cust), json={"decision": "Approved"})
    started = client.post(f"/diagnoses/{diag}/start-repair", headers=auth(fix), json={"labour_cost": 500}).json()
    repair_id = started["repair"]["repair_id"]

    # 4. Authorization checks on repair notes
    payload = {
        "symptoms": ["vertical green line", "shattered glass"],
        "diagnostic_steps": ["Checked flex cable", "Dry-tested replacement OLED"],
        "technician_tips": "Replace frame gasket cleanly",
        "tags": ["OLED Replacement", "frame_reseal"],
    }
    assert client.post(f"/repairs/{repair_id}/notes", headers=auth(cust), json=payload).status_code == 403
    assert client.post(f"/repairs/{repair_id}/notes", headers=auth(med), json=payload).status_code == 404

    # 5. Idempotent upsert: posting twice updates in place, never creates duplicates
    first = client.post(f"/repairs/{repair_id}/notes", headers=auth(fix), json=payload)
    assert first.status_code == 200
    assert "oled_replacement" in first.json()["tags"]
    second = client.post(f"/repairs/{repair_id}/notes", headers=auth(fix), json={**payload, "tags": ["oled_replacement", "resealed"]})
    assert second.status_code == 200
    assert mongo.get_mongo_db().repair_notes.count_documents({"repair_id": repair_id}) == 1

    # 6. Customer can read repair notes and full event timeline
    assert client.get(f"/repairs/{repair_id}/notes", headers=auth(cust)).status_code == 200
    events = client.get(f"/requests/{rid}/events", headers=auth(cust)).json()["events"]
    stages = [e["stage"] for e in events]
    assert ["Submitted", "Repairer Selected", "Diagnosed", "Approved", "Repair Started"] == stages[:5]

    # 7. GET /requests/{id} embeds device_specs, repair_note, and event_log
    full_req = client.get(f"/requests/{rid}", headers=auth(cust)).json()
    assert full_req["device_specs"]["device_model_id"] == 1
    assert full_req["repair_note"]["repair_id"] == repair_id
    assert len(full_req["event_log"]) >= 5
