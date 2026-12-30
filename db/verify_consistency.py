"""Read-only check that PostgreSQL and MongoDB agree and that the data makes sense.

Run from the project folder:  python db/verify_consistency.py
Exits with code 1 if any check fails. Changes nothing.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import psycopg2  # noqa: E402
from app import mongo  # noqa: E402
from app.db import DSN  # noqa: E402

pg = psycopg2.connect(DSN)
pg.set_session(readonly=True)
mdb = mongo.get_mongo_db()
failed = 0


def sql(text):
    with pg.cursor() as cur:
        cur.execute(text)
        return cur.fetchall()


def check(name, problems):
    """problems: a count or a collection of offending ids; empty / 0 means the check passed."""
    global failed
    n = problems if isinstance(problems, int) else len(problems)
    failed += bool(n)
    extra = "" if not n else f"  -> {n} problem(s) {'' if isinstance(problems, int) else sorted(problems)[:8]}"
    print(f"[{'FAIL' if n else ' OK '}] {name}{extra}")


print("PostgreSQL")
bad = lambda text: sql(text)[0][0]  # noqa: E731
check("Total cost = labour + parts for every repair", bad("""SELECT count(*) FROM repairs r WHERE total_cost <> labour_cost +
      COALESCE((SELECT sum(quantity * unit_cost_at_repair) FROM repair_parts p WHERE p.repair_id = r.repair_id), 0)"""))
check("Every part fits the device it was used on", bad("""SELECT count(*) FROM repair_parts rp JOIN parts p USING (part_id) JOIN repairs r USING (repair_id)
      JOIN diagnoses d USING (diagnosis_id) JOIN repair_requests q USING (request_id) WHERE p.device_model_id <> q.device_model_id"""))
check("Every repair comes from an approved diagnosis", bad("SELECT count(*) FROM repairs JOIN diagnoses USING (diagnosis_id) WHERE customer_decision <> 'Approved'"))
check("Completed requests and completed repairs match", bad("""SELECT count(*) FROM repair_requests q LEFT JOIN diagnoses d ON d.request_id = q.request_id AND d.customer_decision = 'Approved'
      LEFT JOIN repairs r USING (diagnosis_id) WHERE (q.status = 'Completed') <> COALESCE(r.status = 'Completed', FALSE)"""))
check("Dates run in order: request, diagnosis, start, completion", bad("""SELECT count(*) FROM repairs r JOIN diagnoses d USING (diagnosis_id) JOIN repair_requests q USING (request_id)
      WHERE d.diagnosis_date < q.request_date OR r.start_date < d.diagnosis_date OR r.completion_date < r.start_date"""))
check("No repair or feedback is dated in the future", bad("""SELECT (SELECT count(*) FROM repairs WHERE completion_date > CURRENT_DATE) + (SELECT count(*) FROM feedback WHERE feedback_date > CURRENT_DATE)"""))
check("Shops only repaired devices they specialise in", bad("""SELECT count(*) FROM repair_requests q JOIN repairers s ON s.repairer_id = q.selected_repairer_id
      JOIN device_models m USING (device_model_id) WHERE s.specialization NOT IN ('Both', m.category)"""))
check("Warranties start on the completion date", bad("SELECT count(*) FROM warranties w JOIN repairs r USING (repair_id) WHERE w.start_date <> r.completion_date"))

print("\nPostgreSQL and MongoDB together")
repairs = {r[0]: r[1:] for r in sql("""SELECT r.repair_id, q.device_model_id, d.diagnosed_fault_id, q.selected_repairer_id
      FROM repairs r JOIN diagnoses d USING (diagnosis_id) JOIN repair_requests q USING (request_id)""")}
notes = {n["repair_id"]: (n["device_model_id"], n["fault_id"], n["repairer_id"]) for n in mdb.repair_notes.find({})}
check("No technician note points to a missing repair", set(notes) - set(repairs))
check("Notes carry the same device, fault and shop as the repair", {i for i, v in notes.items() if i in repairs and repairs[i] != v})
models = {r[0]: r[1:] for r in sql("SELECT device_model_id, brand, model_name FROM device_models")}
specs = {s["device_model_id"]: s for s in mdb.device_specs.find({})}
check("Every device model has specs, and no extra ones exist", set(models) ^ set(specs))
check("Specs are for the right device and not a placeholder", {i for i, s in specs.items() if i in models and ((s["brand"], s["model_name"]) != models[i] or "modular_serviceability" in s["specs"])})
requests = {r[0]: r[1] for r in sql("SELECT request_id, status FROM repair_requests")}
times = {e["request_id"]: [x["at"] for x in e.get("events", [])] for e in mdb.repair_event_log.find({})}
check("Timeline events are in time order", {i for i, t in times.items() if t != sorted(t)})
logs = {e["request_id"]: [x["stage"] for x in e.get("events", [])] for e in mdb.repair_event_log.find({})}
check("Every request has an event timeline", set(requests) - set(logs))
check("No timeline points to a missing request", set(logs) - set(requests))
check("Completed requests have a Completed event", {i for i, s in requests.items() if s == "Completed" and "Completed" not in logs.get(i, [])})
shops = {r[0]: r[1] for r in sql("SELECT repairer_id, shop_name FROM repairers")}
signals = {s["repairer_id"]: s["shop_name"] for s in mdb.repairer_external_signals.find({})}
check("Every shop has a location/rating record (after adding a shop, press Sync in Insights)", {i for i in shops if signals.get(i) != shops[i]} | (set(signals) - set(shops)))

print(f"\n{len(requests)} requests, {len(repairs)} repairs, {len(shops)} shops, {len(notes)} notes, {len(logs)} timelines")
print("All checks passed." if not failed else f"{failed} check(s) failed.")
sys.exit(1 if failed else 0)
