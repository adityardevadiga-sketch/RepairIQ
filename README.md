# RepairIQ API (FastAPI + PostgreSQL + MongoDB)

Prerequisites: the `repairiq` PostgreSQL database is created and loaded, MongoDB 6.0+ is running on `localhost:27017`, Python 3.11+.

## Run (Windows)

```
cd repairiq-backend\api
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy _.env.example .env          (set PostgreSQL DATABASE_URL and MONGO_URL)
python db/seed_mongo.py          (populates MongoDB device_specs, repair_notes & repair_event_log)
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try every endpoint. To call protected endpoints: use `POST /auth/login`, copy the `token`, press the **Authorize** button at the top and paste it.

Demo logins (password `demo123`): customer `customer@demo.com`, repairer `fixit@demo.com`.

## Endpoints

| Endpoint | Who | Purpose |
| --- | --- | --- |
| `GET /locations`, `/device-models`, `/faults` | anyone | dropdown data |
| `POST /auth/register/customer`, `/auth/register/repairer` | anyone | create an account, returns a token |
| `POST /auth/login`, `GET /auth/me` | anyone / signed in | log in as `customer` or `repairer` |
| `POST /requests` | customer | submit a repair request |
| `GET /requests`, `GET /requests/{id}` | customer / repairer | own requests / requests assigned to the shop |
| `GET /requests/{id}/repairers` | customer | ranked repairers from `find_repairers()` |
| `POST /requests/{id}/select-repairer` | customer | choose a repairer |
| `POST /requests/{id}/diagnosis` | repairer | record the diagnosis and estimate (again after a rejection) |
| `POST /diagnoses/{id}/decision` | customer | `Approved` or `Rejected` |
| `POST /diagnoses/{id}/start-repair` | repairer | start the repair (only for an approved diagnosis) |
| `POST /repairs/{id}/parts`, `DELETE /repairs/{id}/parts/{part_id}` | repairer | add or remove parts; stock and total cost update automatically |
| `POST /repairs/{id}/complete` | repairer | result, payment, labour cost, optional warranty |
| `POST /repairs/{id}/feedback` | customer | rating 1 to 5 and comments, once per repair |
| `GET /requests/{id}` | customer / repairer | now includes diagnoses, repair, parts, warranty and feedback |
| `GET /inventory`, `POST /inventory/restock` | repairer | the shop's stock and restocking |
| `GET /parts?device_model_id=` | anyone | parts catalogue, optionally for one device model |

### Analytics (all need a token)

| Endpoint | Who | Purpose |
| --- | --- | --- |
| `GET /analytics/repairers` | anyone signed in | ranking from `repairer_performance`; filters `area`, `min_repairs`, `sort`, `order` |
| `GET /analytics/repairers/{id}` | anyone signed in | one repairer: results by fault category and rating spread |
| `GET /analytics/estimate?device_model_id=&fault_id=` | anyone signed in | expected cost range, time and success rate for a device and fault |
| `GET /analytics/device-fault-stats` | anyone signed in | view `device_fault_stats`; filters `device_model_id`, `fault_id`, `min_repairs` |
| `GET /analytics/average-cost` | anyone signed in | view `average_repair_cost` by device and fault category |
| `GET /analytics/common-failures` | anyone signed in | view `common_device_failures`; `device_model_id`, `top` |
| `GET /analytics/spare-parts` | repairer | view `spare_part_usage`; `sort`, `part_category`, `limit` |
| `GET /analytics/my-shop` | repairer | dashboard: KPIs, revenue, pipeline, monthly trend, top faults, low stock |

### NoSQL — MongoDB (`repair_notes`, `device_specs`, `repair_event_log`)

| Endpoint | Who | Purpose |
| --- | --- | --- |
| `GET /device-models/{id}/specs` | anyone | category-specific hardware specs & repairability notes from `device_specs` |
| `GET /requests/{id}/events` | customer / repairer | timestamped lifecycle timeline from `repair_event_log` |
| `GET /repairs/{id}/notes` | customer / repairer | technician symptoms, steps, tips & tags from `repair_notes` |
| `POST /repairs/{id}/notes` | assigned repairer | idempotent upsert of technician notes (unique `repair_id` key) |
| `GET /analytics/diagnostic-tags` | anyone signed in | top MongoDB diagnostic tags & common steps for a `device_model_id` & `fault_id` |

## Try the whole flow in /docs

1. Log in as `customer@demo.com`, authorize, `POST /requests`, then `POST /requests/{id}/select-repairer` with `{"repairer_id": 1}`.
2. Log out of Authorize, log in as `fixit@demo.com`, authorize, and `POST /requests/{id}/diagnosis`.
3. Switch back to the customer and `POST /diagnoses/{id}/decision` with `Approved`.
4. As the repairer: `start-repair`, add parts, then `complete` (try `warranty_days: 90`).
5. As the customer: `POST /repairs/{id}/feedback`, then `GET /requests/{id}` to see everything together.

## Tests

```
pytest -v
```
They use the seeded database and clean up the rows they create.
