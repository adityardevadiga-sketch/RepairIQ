"""API tests against the seeded database.  Run from the api folder:  pytest -v
They create a few rows with emails starting 'apitest-' and delete them afterwards."""
import time
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import _get_pool

client = TestClient(app)
STAMP = str(int(time.time()))


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def login(role, email, password="demo123"):
    return client.post("/auth/login", json={"role": role, "email": email, "password": password})


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    conn = _get_pool().getconn()
    with conn.cursor() as cur:
        cur.execute("""DELETE FROM repair_requests WHERE device_serial_no = 'SN-TEST-1'
                       OR customer_id IN (SELECT customer_id FROM customers WHERE email LIKE 'apitest-%')""")
        cur.execute("DELETE FROM customers WHERE email LIKE 'apitest-%'")
        cur.execute("DELETE FROM repairers WHERE email LIKE 'apitest-%'")
    conn.commit()
    _get_pool().putconn(conn)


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
    assert r.status_code == 200 and r.json()["user"]["name"] == "FixIt Hub"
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
    assert chosen.status_code == 200 and chosen.json()["status"] == "Repairer Selected" and chosen.json()["selected_shop"] == "FixIt Hub"

    assert client.get(f"/requests/{rid}", headers=auth(fix)).status_code == 200              # now visible to the shop
    assert rid in [r["request_id"] for r in client.get("/requests", headers=auth(fix)).json()]
    assert rid in [r["request_id"] for r in client.get("/requests", headers=auth(cust)).json()]
    assert rid not in [r["request_id"] for r in client.get("/requests", headers=auth(lap)).json()]
    assert client.get("/requests", headers=auth(other)).json() == []
