"""Analytics endpoint tests (read-only). The numbers are cross-checked against direct SQL on the seeded database."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import _get_pool

client = TestClient(app)


def token(role, email):
    return client.post("/auth/login", json={"role": role, "email": email, "password": "demo123"}).json()["token"]


def sql(query, params=None):
    conn = _get_pool().getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()
    finally:
        conn.rollback()
        _get_pool().putconn(conn)


@pytest.fixture(scope="module")
def H():
    return {"cust": {"Authorization": f"Bearer {token('customer', 'customer@demo.com')}"},
            "fix": {"Authorization": f"Bearer {token('repairer', 'fixit@demo.com')}"}}


def test_access_rules(H):
    assert client.get("/analytics/repairers").status_code == 401
    assert client.get("/analytics/my-shop", headers=H["cust"]).status_code == 403
    assert client.get("/analytics/spare-parts", headers=H["cust"]).status_code == 403
    assert client.get("/analytics/repairers", headers=H["cust"]).status_code == 200      # customers can compare repairers


def test_repairer_ranking_filters_and_sorting(H):
    rows = client.get("/analytics/repairers", headers=H["cust"]).json()
    assert len(rows) == sql("SELECT count(*) FROM repairers")[0][0]        # every registered shop, however many there are
    counts = [r["repairs_completed"] for r in rows]
    assert counts == sorted(counts, reverse=True)
    cheap = client.get("/analytics/repairers", params={"sort": "avg_total_cost", "order": "asc"}, headers=H["cust"]).json()
    raw_costs = [r["avg_total_cost"] for r in cheap]
    costs = [float(c) for c in raw_costs if c is not None]
    assert costs == sorted(costs)
    assert raw_costs[len(costs):] == [None] * (len(raw_costs) - len(costs))   # shops without repairs come last
    area = client.get("/analytics/repairers", params={"area": "koramangala"}, headers=H["cust"]).json()
    assert area and all(r["area"] == "Koramangala" for r in area)
    busy = client.get("/analytics/repairers", params={"min_repairs": 50}, headers=H["cust"]).json()
    assert all(r["repairs_completed"] >= 50 for r in busy)
    assert client.get("/analytics/repairers", params={"sort": "password_hash"}, headers=H["cust"]).status_code == 422


def test_repairer_profile_matches_sql(H):
    p = client.get("/analytics/repairers/1", headers=H["cust"]).json()
    completed = sql("SELECT count(*) FROM repair_facts WHERE repairer_id = 1")[0][0]
    ratings = sql("SELECT count(*) FROM feedback f JOIN repair_facts r ON r.repair_id = f.repair_id WHERE r.repairer_id = 1")[0][0]
    assert p["shop_name"] == "iFix India (Koramangala)" and p["repairs_completed"] == completed
    assert sum(c["repairs"] for c in p["by_fault_category"]) == completed
    assert sum(r["n"] for r in p["rating_distribution"]) == ratings
    assert client.get("/analytics/repairers/999", headers=H["cust"]).status_code == 404


def test_device_fault_stats_and_estimate_agree(H):
    stats = client.get("/analytics/device-fault-stats", params={"device_model_id": 1, "fault_id": 5}, headers=H["cust"]).json()
    est = client.get("/analytics/estimate", params={"device_model_id": 1, "fault_id": 5}, headers=H["cust"]).json()
    direct = sql("SELECT count(*), round(avg(total_cost), 2) FROM repair_facts WHERE device_model_id = 1 AND fault_id = 5")[0]
    assert len(stats) == 1 and stats[0]["repairs"] == est["repairs"] == direct[0]
    assert float(est["avg_cost"]) == float(direct[1])
    assert est["device"] == "Samsung Galaxy S23" and est["fault_name"] == "Cracked screen"
    assert float(est["min_cost"]) <= float(est["typical_low"]) <= float(est["typical_high"]) <= float(est["max_cost"])
    assert client.get("/analytics/estimate", params={"device_model_id": 999, "fault_id": 5}, headers=H["cust"]).status_code == 404
    assert client.get("/analytics/estimate", params={"device_model_id": 1}, headers=H["cust"]).status_code == 422
    ordered = client.get("/analytics/device-fault-stats", params={"limit": 10}, headers=H["cust"]).json()
    assert len(ordered) == 10 and [r["repairs"] for r in ordered] == sorted([r["repairs"] for r in ordered], reverse=True)


def test_estimate_without_history(H):
    empty = sql("""SELECT dm.device_model_id, ft.fault_id FROM device_models dm CROSS JOIN faults ft
                    WHERE NOT EXISTS (SELECT 1 FROM repair_facts f WHERE f.device_model_id = dm.device_model_id AND f.fault_id = ft.fault_id)
                    LIMIT 1""")
    if not empty:
        pytest.skip("every model/fault pair has history in this data set")
    est = client.get("/analytics/estimate", params={"device_model_id": empty[0][0], "fault_id": empty[0][1]}, headers=H["cust"]).json()
    assert est["repairs"] == 0 and est["avg_cost"] is None


def test_average_cost_and_common_failures(H):
    laptop = client.get("/analytics/average-cost", params={"device_category": "Laptop"}, headers=H["cust"]).json()
    assert laptop and all(r["device_category"] == "Laptop" for r in laptop)
    assert all(float(r["min_total"]) <= float(r["avg_total"]) <= float(r["max_total"]) for r in laptop)
    assert client.get("/analytics/average-cost", params={"device_category": "Tablet"}, headers=H["cust"]).status_code == 422
    top = client.get("/analytics/common-failures", params={"device_model_id": 2, "top": 3}, headers=H["cust"]).json()
    assert top and all(r["model_name"] == "iPhone 13" and r["failure_rank"] <= 3 for r in top)
    assert top[0]["failure_rank"] == 1 and top[0]["repairs"] == max(r["repairs"] for r in top)


def test_spare_parts_and_my_shop(H):
    parts = client.get("/analytics/spare-parts", params={"limit": 5}, headers=H["fix"]).json()
    used = [p["units_used"] for p in parts]
    assert len(parts) == 5 and used == sorted(used, reverse=True)
    by_rev = client.get("/analytics/spare-parts", params={"sort": "parts_revenue", "limit": 5}, headers=H["fix"]).json()
    rev = [float(p["parts_revenue"]) for p in by_rev]
    assert rev == sorted(rev, reverse=True)

    shop = client.get("/analytics/my-shop", headers=H["fix"]).json()
    completed = sql("SELECT count(*), sum(total_cost) FROM repair_facts WHERE repairer_id = 1")[0]
    assert shop["shop"]["shop_name"] == "iFix India (Koramangala)" and shop["shop"]["repairs_completed"] == completed[0]
    assert round(float(shop["revenue_collected"]) + float(shop["payment_outstanding"]), 2) == float(completed[1])
    assert set(shop["pipeline"]) == {"Repairer Selected", "Diagnosed", "Approved", "Rejected", "Completed"}
    assert len(shop["monthly"]) <= 12 and sum(m["repairs"] for m in shop["monthly"]) <= completed[0]
    months = [m["month"] for m in shop["monthly"]]
    assert months == sorted(months)
    assert len(shop["top_faults"]) <= 5 and all(s["quantity"] <= 2 for s in shop["low_stock"])
    roomy = client.get("/analytics/my-shop", params={"low_stock_at": 100}, headers=H["fix"]).json()
    assert len(roomy["low_stock"]) == min(10, sql("SELECT count(*) FROM inventory WHERE repairer_id = 1")[0][0])
