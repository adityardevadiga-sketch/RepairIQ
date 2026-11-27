# RepairIQ API (FastAPI + PostgreSQL)

Prerequisites: the `repairiq` database is created and loaded (see `../db/README.md`), Python 3.11+.

## Run (Windows)

```
cd repairiq-backend\api
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          (then open .env and put your PostgreSQL password in DATABASE_URL)
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to try every endpoint. To call protected endpoints: use `POST /auth/login`, copy the `token`, press the **Authorize** button at the top and paste it.

Demo logins (password `demo123`): customer `customer@demo.com`, repairer `fixit@demo.com`.

## Endpoints in this part

| Endpoint | Who | Purpose |
| --- | --- | --- |
| `GET /locations`, `/device-models`, `/faults` | anyone | dropdown data |
| `POST /auth/register/customer`, `/auth/register/repairer` | anyone | create an account, returns a token |
| `POST /auth/login`, `GET /auth/me` | anyone / signed in | log in as `customer` or `repairer` |
| `POST /requests` | customer | submit a repair request |
| `GET /requests`, `GET /requests/{id}` | customer / repairer | own requests / requests assigned to the shop |
| `GET /requests/{id}/repairers` | customer | ranked repairers from `find_repairers()` |
| `POST /requests/{id}/select-repairer` | customer | choose a repairer |

## Tests

```
pytest -v
```
They use the seeded database and clean up the rows they create.
