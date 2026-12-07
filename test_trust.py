"""Anti-gaming & Trust Engine verification: immutability triggers, Bayesian smoothing, trust audit, two-key outcome."""
from copy import deepcopy
import psycopg2
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import _get_pool
from app import mongo

client = TestClient(app)


def _login(role, email, password="demo123"):
    return client.post("/auth/login", json={"role": role, "email": email, "password": password}).json()["token"]


def _auth(tok):
    return {"Authorization": f"Bearer {tok}"}


def test_completed_repair_immutability_triggers():
    """Completed repairs and their parts must reject direct UPDATE / INSERT tampering via PostgreSQL triggers."""
    conn = _get_pool().getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT repair_id FROM repairs WHERE status = 'Completed' ORDER BY repair_id LIMIT 1")
            repair_id = cur.fetchone()[0]
            with pytest.raises(psycopg2.Error) as exc_rep:
                cur.execute("UPDATE repairs SET total_cost = total_cost + 500 WHERE repair_id = %s", (repair_id,))
            assert "immutable" in str(exc_rep.value).lower()
            conn.rollback()

            cur.execute("SELECT part_id FROM parts WHERE device_model_id IS NULL LIMIT 1")
            part_id = cur.fetchone()[0]
            with pytest.raises(psycopg2.Error) as exc_part:
                cur.execute(
                    "INSERT INTO repair_parts (repair_id, part_id, quantity, unit_cost_at_repair) VALUES (%s, %s, 1, 500) "
                    "ON CONFLICT (repair_id, part_id) DO UPDATE SET quantity = repair_parts.quantity + 1",
                    (repair_id, part_id),
                )
            assert "completed" in str(exc_part.value).lower()
            conn.rollback()
    finally:
        conn.rollback()
        _get_pool().putconn(conn)


def test_bayesian_smoothing_and_enriched_matching():
    """find_repairers() shrinks small sample sizes via Bayesian prior and returns external verification fields."""
    cust = _login("customer", "customer@demo.com")
    rows = client.get("/requests/201/repairers", headers=_auth(cust)).json()
    assert len(rows) >= 2
    by_name = {r["shop_name"]: r for r in rows}
    quick = by_name["QuickScreen Lab"]
    assert quick["similar_repairs"] == 1
    assert 0.80 <= float(quick["success_rate"]) < 0.90  # shrunk from 1.0000 to ~0.8333
    assert {"trust_status", "bounce_back_count", "avg_quote_drift_pct", "gstin_verified", "google_rating", "divergence_alert"} <= set(quick)


def test_trust_audit_endpoint():
    """GET /analytics/trust-audit merges PostgreSQL repairer_trust_audit with MongoDB external signals."""
    cust = _login("customer", "customer@demo.com")
    rows = client.get("/analytics/trust-audit", headers=_auth(cust)).json()
    assert len(rows) == 10
    scores = [r["blended_trust_score"] for r in rows]
    assert scores == sorted(scores, reverse=True)
    by_name = {r["shop_name"]: r for r in rows}
    assert by_name["FixIt Hub"]["external_signal"]["gstin_verified"] is True
    nova = by_name["Nova Laptop Care"]
    assert nova["external_signal"]["gstin_verified"] is False
    assert nova["divergence_alert"] is True


def test_two_key_customer_outcome_verification():
    """Only the owning customer can verify/dispute a Completed repair outcome; restores MongoDB snapshot on exit."""
    cust = _login("customer", "customer@demo.com")
    fix = _login("repairer", "fixit@demo.com")

    conn = _get_pool().getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT r.repair_id, rq.request_id
                  FROM repairs r
                  JOIN diagnoses d ON d.diagnosis_id = r.diagnosis_id
                  JOIN repair_requests rq ON rq.request_id = d.request_id
                  JOIN customers c ON c.customer_id = rq.customer_id
                 WHERE c.email = 'customer@demo.com' AND r.status = 'Completed'
                 ORDER BY rq.request_id DESC LIMIT 1
            """)
            repair_id, req_id = cur.fetchone()
    finally:
        _get_pool().putconn(conn)

    mdb = mongo.get_mongo_db()
    snapshot = deepcopy(mdb.repair_event_log.find_one({"request_id": req_id}))
    try:
        assert client.post(
            f"/repairs/{repair_id}/verify-outcome",
            json={"status": "Confirmed"},
            headers=_auth(fix),
        ).status_code == 403

        res = client.post(
            f"/repairs/{repair_id}/verify-outcome",
            json={"status": "Confirmed", "note": "Verified working cleanly in pytest"},
            headers=_auth(cust),
        )
        assert res.status_code == 200
        body = res.json()
        assert body["customer_outcome"]["status"] == "Confirmed"
        assert body["event_log"][-1]["stage"] == "Outcome Confirmed"

        detail = client.get(f"/requests/{req_id}", headers=_auth(cust)).json()
        assert detail["customer_outcome"]["status"] == "Confirmed"
    finally:
        if snapshot is not None:
            mdb.repair_event_log.replace_one({"request_id": req_id}, snapshot)
        else:
            mdb.repair_event_log.delete_one({"request_id": req_id})
