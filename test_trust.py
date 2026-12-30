"""Anti-gaming & Trust Engine verification: immutability triggers, Bayesian smoothing, trust audit, two-key outcome."""
from copy import deepcopy
import psycopg2
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import _get_pool
from app import external_sync, mongo

client = TestClient(app)


def _login(role, email, password="demo123"):
    return client.post("/auth/login", json={"role": role, "email": email, "password": password}).json()["token"]


def _auth(tok):
    return {"Authorization": f"Bearer {tok}"}


def _sql(query):
    conn = _get_pool().getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(query)
            return cur.fetchall()
    finally:
        conn.rollback()
        _get_pool().putconn(conn)


@pytest.fixture(scope="module")
def sync_result():
    """Sync once from OpenStreetMap, so no test depends on what an earlier run left in MongoDB."""
    res = client.post("/analytics/sync-external", headers=_auth(_login("customer", "customer@demo.com")))
    assert res.status_code == 200
    return res.json()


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

            with pytest.raises(psycopg2.Error) as exc_del:
                cur.execute("DELETE FROM repair_parts WHERE repair_id IN (SELECT repair_id FROM repairs WHERE status = 'Completed')")
            assert "completed" in str(exc_del.value).lower()
            conn.rollback()

            with pytest.raises(psycopg2.Error):                # a paid repair cannot go back to unpaid
                cur.execute("UPDATE repairs SET payment_status = 'Pending' WHERE status = 'Completed' AND payment_status = 'Paid'")
            conn.rollback()
    finally:
        conn.rollback()
        _get_pool().putconn(conn)


def test_bayesian_smoothing_and_enriched_matching(sync_result):
    """find_repairers() shrinks small sample sizes via Bayesian prior and returns live OpenStreetMap fields."""
    cust = _login("customer", "customer@demo.com")
    rows = client.get("/requests/201/repairers", headers=_auth(cust)).json()
    assert len(rows) >= 2
    by_name = {r["shop_name"]: r for r in rows}
    gadjoy = by_name["Gadjoy Repair Services"]
    assert gadjoy["similar_repairs"] == 1
    assert 0.80 <= float(gadjoy["success_rate"]) < 0.90  # shrunk from 1.0000 to ~0.8333
    assert {"trust_status", "bounce_back_count", "avg_quote_drift_pct", "osm_verified", "osm_url", "google_maps_url", "divergence_alert"} <= set(gadjoy)
    assert gadjoy["osm_verified"] is True
    assert gadjoy["osm_url"].startswith("https://www.openstreetmap.org/node/")


def test_trust_audit_and_live_sync_endpoint(sync_result):
    """GET /analytics/trust-audit & POST /analytics/sync-external use real OpenStreetMap data and zero fake ratings."""
    cust = _login("customer", "customer@demo.com")
    shop_ids = {r[0] for r in _sql("SELECT repairer_id FROM repairers")}
    mapped = shop_ids & set(external_sync.OSM_NODE_MAP)
    assert len(mapped) == 10                                   # the ten seeded shops are all still there
    assert sync_result["synced"] == len(shop_ids)
    assert sync_result["osm_verified"] == len(mapped), sync_result

    rows = client.get("/analytics/trust-audit", headers=_auth(cust)).json()
    assert {r["repairer_id"] for r in rows} == shop_ids
    for r in rows:                                             # a shop we have no OSM node for is never shown as verified
        assert r["external_signal"]["osm_verified"] is (r["repairer_id"] in mapped)
    scores = [r["blended_trust_score"] for r in rows]
    assert scores == sorted(scores, reverse=True)
    by_name = {r["shop_name"]: r for r in rows}
    ifix = by_name["iFix India (Koramangala)"]
    assert ifix["external_signal"]["osm_verified"] is True
    assert ifix["external_signal"]["osm_website"] == "https://www.ifixindia.in/"
    manual = external_sync.load_manual_ratings()
    for r in rows:                                             # a rating is only ever shown with a real source
        ext = r["external_signal"]
        if ext["google_source"] == "google_maps_manual":
            assert ext["google_rating"] == manual[r["shop_name"]]["rating"]
        elif ext["google_source"] != "google_places_api_live":
            assert ext["google_rating"] is None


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


def test_osm_outage_keeps_verified_data(monkeypatch):
    """An unreachable OSM must not turn verified shops into unverified ones. Uses its own throwaway MongoDB database."""
    monkeypatch.setattr(mongo, "MONGO_DB", "repairiq_pytest")
    mdb = mongo.get_mongo_db()
    assert mdb.name == "repairiq_pytest"
    node = external_sync.OSM_NODE_MAP[1]
    element = {"id": node, "lat": 12.9, "lon": 77.6, "tags": {"name": "Shop one", "website": "https://example.com/"}}
    conn = _get_pool().getconn()
    try:
        monkeypatch.setattr(external_sync, "_fetch_osm_nodes", lambda ids: None)          # OSM down on the very first sync
        external_sync.sync_external_signals(conn)
        first = client.get("/analytics/trust-audit", headers=_auth(_login("customer", "customer@demo.com"))).json()
        assert not any(r["divergence_alert"] for r in first)

        monkeypatch.setattr(external_sync, "_fetch_osm_nodes", lambda ids: {node: element})
        assert external_sync.sync_external_signals(conn)["osm_verified"] == 1

        monkeypatch.setattr(external_sync, "_fetch_osm_nodes", lambda ids: None)          # outage
        out = external_sync.sync_external_signals(conn)
        assert out["osm_reachable"] is False and out["osm_verified"] == 1
        kept, never_verified = mongo.get_external_signal(1), mongo.get_external_signal(2)
        assert kept["osm_verified"] is True and kept["osm_website"] == "https://example.com/"
        assert kept["data_source"].startswith("openstreetmap_cached")
        assert never_verified["osm_verified"] is False and never_verified["osm_checked"] is True

        monkeypatch.setattr(external_sync, "_fetch_osm_nodes", lambda ids: {-1: {}})      # OSM answers, node is gone
        external_sync.sync_external_signals(conn)
        assert mongo.get_external_signal(1)["osm_verified"] is False
    finally:
        conn.rollback()
        _get_pool().putconn(conn)
        mdb.client.drop_database("repairiq_pytest")
