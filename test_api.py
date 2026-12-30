"""API tests against the seeded database.  Run from the api folder:  pytest -v
They create a few rows with emails starting 'apitest-' and delete them afterwards."""
import time
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import _get_pool
from app import mongo

client = TestClient(app)
STAMP = str(int(time.time()))


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def login(role, email, password="demo123"):
    return client.post("/auth/login", json={"role": role, "email": email, "password": password})


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    """Snapshot the stock of the test shops, and afterwards delete everything the tests created and restore the stock."""
    conn = _get_pool().getconn()
    with conn.cursor() as cur:
        cur.execute("SELECT quantity, last_updated, repairer_id, part_id FROM inventory WHERE repairer_id IN (1, 2)")
        snapshot = cur.fetchall()
    conn.commit()
    yield
    with conn.cursor() as cur:
        cur.execute("SET LOCAL repairiq.maintenance = 'on'")
        cur.execute("""CREATE TEMP TABLE t AS SELECT request_id FROM repair_requests WHERE device_serial_no LIKE 'SN-TEST-%'
                       OR customer_id IN (SELECT customer_id FROM customers WHERE email LIKE 'apitest-%')""")
        cur.execute("SELECT request_id FROM t")
        rids = [r[0] for r in cur.fetchall()]
        cur.execute("""CREATE TEMP TABLE tr AS SELECT r.repair_id FROM repairs r JOIN diagnoses d ON d.diagnosis_id = r.diagnosis_id
                       WHERE d.request_id IN (SELECT request_id FROM t)""")
        cur.execute("DELETE FROM feedback WHERE repair_id IN (SELECT repair_id FROM tr)")
        cur.execute("DELETE FROM warranties WHERE repair_id IN (SELECT repair_id FROM tr)")
        cur.execute("DELETE FROM repair_parts WHERE repair_id IN (SELECT repair_id FROM tr)")
        cur.execute("DELETE FROM repairs WHERE repair_id IN (SELECT repair_id FROM tr)")
        cur.execute("DELETE FROM diagnoses WHERE request_id IN (SELECT request_id FROM t)")
        cur.execute("DELETE FROM repair_requests WHERE request_id IN (SELECT request_id FROM t)")
        cur.execute("DELETE FROM customers WHERE email LIKE 'apitest-%'")
        cur.execute("DELETE FROM repairers WHERE email LIKE 'apitest-%'")
        # Put the existing stock rows back exactly as they were; never delete them.
        cur.executemany("UPDATE inventory SET quantity = %s, last_updated = %s WHERE repairer_id = %s AND part_id = %s", snapshot)
    conn.commit()
    _get_pool().putconn(conn)
    if rids and mongo.mongo_status()["status"] == "ok":
        mongo.get_mongo_db().repair_event_log.delete_many({"request_id": {"$in": rids}})


def test_health_and_catalog():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/locations").json()) == 10
    assert len(client.get("/faults").json()) == 18
    laptops = client.get("/device-models", params={"category": "Laptop"}).json()
    assert len(laptops) == 6 and all(m["category"] == "Laptop" for m in laptops)


def test_login_roles_and_errors():
    c = login("customer", "customer@demo.com")
    assert c.status_code == 200 and c.json()["user"]["role"] == "customer"
    r = login("repairer", "fixit@demo.com")
    assert r.status_code == 200 and r.json()["user"]["name"] == "iFix India (Koramangala)"
    assert login("customer", "customer@demo.com", "wrong").status_code == 401
    assert login("repairer", "customer@demo.com").status_code == 401          # right email, wrong role
    assert client.get("/auth/me").status_code == 401
    me = client.get("/auth/me", headers=auth(c.json()["token"])).json()
    assert me["email"] == "customer@demo.com" and me["role"] == "customer"


def test_register_validation_and_duplicates():
    body = {"name": "API Tester", "phone": "9876543210", "email": f"apitest-{STAMP}@example.com", "password": "secret1", "location_id": 2}
    ok = client.post("/auth/register/customer", json=body)
    assert ok.status_code == 201 and login("customer", body["email"], "secret1").status_code == 200
    assert client.post("/auth/register/customer", json=body).status_code == 409            # same email again
    assert client.post("/auth/register/customer", json={**body, "email": "bad-email"}).status_code == 422
    assert client.post("/auth/register/customer", json={**body, "email": f"apitest-b{STAMP}@example.com", "password": "123"}).status_code == 422
    assert client.post("/auth/register/customer", json={**body, "email": f"apitest-c{STAMP}@example.com", "location_id": 999}).status_code == 400
    rep = {**body, "email": f"apitest-r{STAMP}@example.com", "shop_name": "Test Shop", "specialization": "Laptop", "experience_years": 2}
    assert client.post("/auth/register/repairer", json=rep).status_code == 201


def test_request_flow():
    cust = login("customer", "customer@demo.com").json()["token"]
    other = login("customer", f"apitest-{STAMP}@example.com", "secret1").json()["token"]
    fix = login("repairer", "fixit@demo.com").json()["token"]
    lap = login("repairer", "lapcare@demo.com").json()["token"]

    body = {"device_model_id": 1, "reported_fault_id": 5, "preferred_location_id": 1,
            "device_serial_no": "SN-TEST-1", "problem_description": "Screen cracked after a fall"}
    assert client.post("/requests", json=body).status_code == 401
    assert client.post("/requests", json=body, headers=auth(fix)).status_code == 403          # repairers cannot raise requests
    created = client.post("/requests", json=body, headers=auth(cust))
    assert created.status_code == 201
    req = created.json()
    rid = req["request_id"]
    assert req["status"] == "Submitted" and req["device"] == "Samsung Galaxy S23" and req["selected_repairer_id"] is None
    assert client.post("/requests", json={**body, "problem_description": "bad"}, headers=auth(cust)).status_code == 422
    assert client.post("/requests", json={**body, "device_model_id": 999}, headers=auth(cust)).status_code == 400

    ranked = client.get(f"/requests/{rid}/repairers", headers=auth(cust)).json()
    assert len(ranked) >= 2 and ranked[0]["score"] >= ranked[-1]["score"]
    assert {"shop_name", "similar_repairs", "success_rate", "avg_cost", "avg_days", "near_preferred"} <= set(ranked[0])

    # privacy: another customer or an unrelated repairer cannot see it
    assert client.get(f"/requests/{rid}", headers=auth(other)).status_code == 404
    assert client.get(f"/requests/{rid}", headers=auth(fix)).status_code == 404

    # a laptop-only shop cannot take a smartphone request
    assert client.post(f"/requests/{rid}/select-repairer", json={"repairer_id": 4}, headers=auth(cust)).status_code == 400
    assert client.post(f"/requests/{rid}/select-repairer", json={"repairer_id": 999}, headers=auth(cust)).status_code == 404
    chosen = client.post(f"/requests/{rid}/select-repairer", json={"repairer_id": 1}, headers=auth(cust))
    assert chosen.status_code == 200 and chosen.json()["status"] == "Repairer Selected" and chosen.json()["selected_shop"] == "iFix India (Koramangala)"

    assert client.get(f"/requests/{rid}", headers=auth(fix)).status_code == 200              # now visible to the shop
    assert rid in [r["request_id"] for r in client.get("/requests", headers=auth(fix)).json()]
    assert rid in [r["request_id"] for r in client.get("/requests", headers=auth(cust)).json()]
    assert rid not in [r["request_id"] for r in client.get("/requests", headers=auth(lap)).json()]
    assert client.get("/requests", headers=auth(other)).json() == []


def test_repair_flow():
    cust = login("customer", "customer@demo.com").json()["token"]
    other = login("customer", f"apitest-{STAMP}@example.com", "secret1").json()["token"]
    fix = login("repairer", "fixit@demo.com").json()["token"]
    med = login("repairer", "medic@demo.com").json()["token"]

    body = {"device_model_id": 1, "reported_fault_id": 5, "preferred_location_id": 1,
            "device_serial_no": "SN-TEST-2", "problem_description": "Screen cracked after a fall"}
    rid = client.post("/requests", json=body, headers=auth(cust)).json()["request_id"]
    assert client.post(f"/requests/{rid}/select-repairer", json={"repairer_id": 1}, headers=auth(cust)).status_code == 200

    # --- diagnosis: only the selected repairer
    d1 = {"diagnosed_fault_id": 5, "estimated_cost": 4500, "findings": "Cracked display, panel replacement needed"}
    assert client.post(f"/requests/{rid}/diagnosis", json=d1, headers=auth(cust)).status_code == 403
    assert client.post(f"/requests/{rid}/diagnosis", json=d1, headers=auth(med)).status_code == 404
    r = client.post(f"/requests/{rid}/diagnosis", json=d1, headers=auth(fix))
    assert r.status_code == 201 and r.json()["status"] == "Diagnosed"
    diag1 = r.json()["diagnoses"][0]["diagnosis_id"]
    assert client.post(f"/requests/{rid}/diagnosis", json=d1, headers=auth(fix)).status_code == 409   # one pending estimate at a time

    # --- the repair cannot start before the customer approves
    early = client.post(f"/diagnoses/{diag1}/start-repair", json={"labour_cost": 600}, headers=auth(fix))
    assert early.status_code == 400 and "not been approved" in early.json()["detail"]

    # --- customer decision: reject, then a cheaper second estimate is approved
    assert client.post(f"/diagnoses/{diag1}/decision", json={"decision": "Rejected"}, headers=auth(fix)).status_code == 403
    assert client.post(f"/diagnoses/{diag1}/decision", json={"decision": "Rejected"}, headers=auth(other)).status_code == 404
    rej = client.post(f"/diagnoses/{diag1}/decision", json={"decision": "Rejected"}, headers=auth(cust))
    assert rej.status_code == 200 and rej.json()["status"] == "Rejected"
    assert client.post(f"/diagnoses/{diag1}/decision", json={"decision": "Approved"}, headers=auth(cust)).status_code == 409
    r2 = client.post(f"/requests/{rid}/diagnosis", json={**d1, "estimated_cost": 3800}, headers=auth(fix)).json()
    diag2 = r2["diagnoses"][-1]["diagnosis_id"]
    appr = client.post(f"/diagnoses/{diag2}/decision", json={"decision": "Approved"}, headers=auth(cust)).json()
    assert appr["status"] == "Approved" and [d["customer_decision"] for d in appr["diagnoses"]] == ["Rejected", "Approved"]

    # --- start the repair
    assert client.post(f"/diagnoses/{diag2}/start-repair", json={"labour_cost": 600}, headers=auth(med)).status_code == 404
    started = client.post(f"/diagnoses/{diag2}/start-repair", json={"labour_cost": 600}, headers=auth(fix))
    assert started.status_code == 201 and started.json()["repair"]["status"] == "In Progress"
    repair_id = started.json()["repair"]["repair_id"]
    assert float(started.json()["repair"]["total_cost"]) == 600
    assert client.post(f"/diagnoses/{diag2}/start-repair", json={}, headers=auth(fix)).status_code == 409

    # --- parts: stock is deducted, total_cost follows, wrong parts and shortages are refused
    stock = {i["part_id"]: i for i in client.get("/inventory", headers=auth(fix)).json()}
    fits = [i for i in stock.values() if i["for_model"] in (None, "Galaxy S23") and i["quantity"] >= 2]
    wrong = next(i for i in stock.values() if i["for_model"] not in (None, "Galaxy S23"))
    part, other_part = fits[0], next(i for i in stock.values() if i["for_model"] in (None, "Galaxy S23") and i["part_id"] != fits[0]["part_id"])
    used = client.post(f"/repairs/{repair_id}/parts", json={"part_id": part["part_id"], "quantity": 1, "unit_cost": 1000}, headers=auth(fix))
    assert used.status_code == 200 and float(used.json()["repair"]["total_cost"]) == 1600
    after = {i["part_id"]: i["quantity"] for i in client.get("/inventory", headers=auth(fix)).json()}
    assert after[part["part_id"]] == part["quantity"] - 1
    wrong_part = client.post(f"/repairs/{repair_id}/parts", json={"part_id": wrong["part_id"]}, headers=auth(fix))
    assert wrong_part.status_code == 400 and "does not fit" in wrong_part.json()["detail"]
    short = client.post(f"/repairs/{repair_id}/parts", json={"part_id": other_part["part_id"], "quantity": other_part["quantity"] + 1}, headers=auth(fix))
    assert short.status_code == 400 and "Not enough stock" in short.json()["detail"]
    gone = client.delete(f"/repairs/{repair_id}/parts/{part['part_id']}", headers=auth(fix))
    assert gone.status_code == 200 and float(gone.json()["repair"]["total_cost"]) == 600 and gone.json()["repair_parts"] == []
    assert {i["part_id"]: i["quantity"] for i in client.get("/inventory", headers=auth(fix)).json()}[part["part_id"]] == part["quantity"]
    client.post(f"/repairs/{repair_id}/parts", json={"part_id": part["part_id"], "quantity": 1, "unit_cost": 1000}, headers=auth(fix))
    assert client.post(f"/repairs/{repair_id}/parts", json={"part_id": part["part_id"]}, headers=auth(med)).status_code == 404

    # --- complete with a 90 day warranty
    assert client.post(f"/repairs/{repair_id}/complete", json={"repair_result": "Successful"}, headers=auth(cust)).status_code == 403
    done = client.post(f"/repairs/{repair_id}/complete", headers=auth(fix), json={
        "repair_result": "Successful", "payment_status": "Paid", "labour_cost": 650,
        "warranty_days": 90, "warranty_terms": "Covers the replaced part only"})
    assert done.status_code == 200
    rep = done.json()["repair"]
    assert done.json()["status"] == "Completed" and rep["status"] == "Completed" and float(rep["total_cost"]) == 1650
    assert date.fromisoformat(rep["warranty_end"]) == date.fromisoformat(rep["completion_date"]) + timedelta(days=90)
    assert client.post(f"/repairs/{repair_id}/complete", json={"repair_result": "Failed"}, headers=auth(fix)).status_code == 409
    assert client.post(f"/repairs/{repair_id}/parts", json={"part_id": part["part_id"]}, headers=auth(fix)).status_code == 409
    assert client.post(f"/repairs/{repair_id}/mark-paid", headers=auth(fix)).status_code == 409             # already paid

    # --- feedback: only the customer, once, rating 1 to 5
    assert client.post(f"/repairs/{repair_id}/feedback", json={"rating": 5}, headers=auth(other)).status_code == 404
    assert client.post(f"/repairs/{repair_id}/feedback", json={"rating": 5}, headers=auth(fix)).status_code == 403
    assert client.post(f"/repairs/{repair_id}/feedback", json={"rating": 6}, headers=auth(cust)).status_code == 422
    fb = client.post(f"/repairs/{repair_id}/feedback", json={"rating": 5, "comments": "Quick and clean job."}, headers=auth(cust))
    assert fb.status_code == 201 and fb.json()["repair"]["feedback_rating"] == 5
    assert client.post(f"/repairs/{repair_id}/feedback", json={"rating": 4}, headers=auth(cust)).status_code == 409

    # --- the full request now shows the whole story to both sides
    for tok in (cust, fix):
        detail = client.get(f"/requests/{rid}", headers=auth(tok)).json()
        assert detail["status"] == "Completed" and len(detail["diagnoses"]) == 2 and detail["repair"]["warranty_period_days"] == 90
        assert detail["repair_parts"][0]["quantity"] == 1


def test_pending_payment_can_be_collected_once():
    cust = login("customer", "customer@demo.com").json()["token"]
    fix = login("repairer", "fixit@demo.com").json()["token"]
    med = login("repairer", "medic@demo.com").json()["token"]
    rid = client.post("/requests", headers=auth(cust), json={"device_model_id": 1, "reported_fault_id": 17, "preferred_location_id": 1,
                      "device_serial_no": "SN-TEST-3", "problem_description": "Stuck on the logo screen"}).json()["request_id"]
    client.post(f"/requests/{rid}/select-repairer", json={"repairer_id": 1}, headers=auth(cust))
    dg = client.post(f"/requests/{rid}/diagnosis", headers=auth(fix), json={"diagnosed_fault_id": 17, "estimated_cost": 700, "findings": "Firmware corrupt"}).json()["diagnoses"][0]["diagnosis_id"]
    client.post(f"/diagnoses/{dg}/decision", json={"decision": "Approved"}, headers=auth(cust))
    rep = client.post(f"/diagnoses/{dg}/start-repair", json={"labour_cost": 700}, headers=auth(fix)).json()["repair"]["repair_id"]
    assert client.post(f"/repairs/{rep}/mark-paid", headers=auth(fix)).status_code == 409                    # not completed yet
    client.post(f"/repairs/{rep}/complete", json={"repair_result": "Successful", "payment_status": "Pending"}, headers=auth(fix))
    assert client.post(f"/repairs/{rep}/mark-paid", headers=auth(cust)).status_code == 403
    assert client.post(f"/repairs/{rep}/mark-paid", headers=auth(med)).status_code == 404
    paid = client.post(f"/repairs/{rep}/mark-paid", headers=auth(fix))
    assert paid.status_code == 200 and paid.json()["repair"]["payment_status"] == "Paid"
    assert float(paid.json()["repair"]["total_cost"]) == 700
    assert client.post(f"/repairs/{rep}/mark-paid", headers=auth(fix)).status_code == 409


def test_inventory_and_parts_catalog():
    fix = login("repairer", "fixit@demo.com").json()["token"]
    cust = login("customer", "customer@demo.com").json()["token"]
    assert client.get("/inventory", headers=auth(cust)).status_code == 403
    assert client.get("/inventory").status_code == 401
    inv = client.get("/inventory", headers=auth(fix)).json()
    p = inv[0]
    again = client.post("/inventory/restock", json={"part_id": p["part_id"], "quantity": 5}, headers=auth(fix)).json()
    assert again["quantity"] == p["quantity"] + 5
    assert client.post("/inventory/restock", json={"part_id": p["part_id"], "quantity": 0}, headers=auth(fix)).status_code == 422
    assert client.post("/inventory/restock", json={"part_id": 9999, "quantity": 1}, headers=auth(fix)).status_code == 400
    fits = client.get("/parts", params={"device_model_id": 1}).json()
    assert fits and all(x["for_model"] in (None, "Galaxy S23") for x in fits)
    assert len(client.get("/parts").json()) == 57
