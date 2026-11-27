# RepairIQ frontend (React + Vite)

Needs Node.js 18+ and the API running on http://localhost:8000 (see `../api/README.md`).

## Run (Windows)

```
cd repairiq-backend\frontend
npm install
npm run dev
```

Open http://localhost:5173. If your API is on another address, copy `.env.example` to `.env` and change `VITE_API_URL`.

Demo logins (password `demo123`): customer `customer@demo.com`, repairer `fixit@demo.com`.

## What is in it

| Role | Screens |
| --- | --- |
| Customer | New request, My requests (compare repairers with a cost estimate, select, approve or reject the estimate, feedback), Insights |
| Repairer | Dashboard (KPIs, revenue, requests by stage, monthly chart, top faults, low stock), Requests (diagnose, start repair, parts, complete with warranty), Inventory (restock), Insights |
| Both | Login and registration for each role; Insights: cost estimator, repairer ranking, common failures, average cost by fault, spare part usage (repairers) |

## Test (optional)

```
npm test
```
This drives the real screens against the running API: a login error, a full repair from request to feedback through both roles, and the inventory and insights pages. It creates one request with serial number `SN-UI-TEST`; remove it afterwards with `psql -d repairiq -f ../db/cleanup_test_data.sql`.

## Production build

```
npm run build
```
