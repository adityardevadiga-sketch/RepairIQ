"""MongoDB integration for semi-structured data: repair_notes, device_specs, repair_event_log.

PostgreSQL remains the ACID system of record. All MongoDB writes are called *after*
PostgreSQL commits, use shared relational IDs (repair_id, request_id, device_model_id,
fault_id, repairer_id), and are idempotent/best-effort so a MongoDB outage never
invalidates a committed relational repair.
"""
from datetime import datetime, timezone
import os
from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError

load_dotenv()
MONGO_URL = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "repairiq")

_client = None
_indexes_ready = False


def _now():
    return datetime.now(timezone.utc)


def _iso(val):
    if isinstance(val, datetime):
        if val.tzinfo is None:                       # PyMongo returns UTC times without a timezone
            val = val.replace(tzinfo=timezone.utc)
        return val.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return val


def _clean_doc(doc):
    if not doc:
        return None
    out = {}
    for k, v in doc.items():
        if k == "_id":
            continue
        if isinstance(v, datetime):
            out[k] = _iso(v)
        elif isinstance(v, list):
            out[k] = [{sk: _iso(sv) for sk, sv in item.items()} if isinstance(item, dict) else _iso(item) for item in v]
        elif isinstance(v, dict):
            out[k] = {sk: _iso(sv) for sk, sv in v.items()}
        else:
            out[k] = v
    return out


def get_mongo_db():
    """Return the MongoDB Database handle (lazy client with short timeout)."""
    global _client, _indexes_ready
    if _client is None:
        _client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=2000, connectTimeoutMS=2000)
    db = _client[MONGO_DB]
    if not _indexes_ready:
        try:
            ensure_indexes(db)
            _indexes_ready = True
        except PyMongoError:
            pass
    return db


def ensure_indexes(db=None):
    """Create unique/lookup indexes matching the hybrid schema design."""
    db = db if db is not None else get_mongo_db()
    db.repair_notes.create_index([("repair_id", ASCENDING)], unique=True)
    db.repair_notes.create_index([("device_model_id", ASCENDING), ("fault_id", ASCENDING)])
    db.repair_notes.create_index([("repairer_id", ASCENDING)])
    db.device_specs.create_index([("device_model_id", ASCENDING)], unique=True)
    db.repair_event_log.create_index([("request_id", ASCENDING)], unique=True)
    db.repair_event_log.create_index([("repair_id", ASCENDING)])
    db.repairer_external_signals.create_index([("repairer_id", ASCENDING)], unique=True)


def mongo_status():
    """Health summary for /health (never raises if MongoDB is stopped)."""
    try:
        db = get_mongo_db()
        db.command("ping")
        return {
            "status": "ok",
            "database": MONGO_DB,
            "repair_notes": db.repair_notes.count_documents({}),
            "device_specs": db.device_specs.count_documents({}),
            "repair_event_log": db.repair_event_log.count_documents({}),
            "external_signals": db.repairer_external_signals.count_documents({}),
        }
    except PyMongoError:
        return {"status": "unavailable", "database": MONGO_DB}


# ---------------------------------------------------------------------------
# device_specs
# ---------------------------------------------------------------------------
def get_device_spec(device_model_id: int):
    try:
        db = get_mongo_db()
        return _clean_doc(db.device_specs.find_one({"device_model_id": int(device_model_id)}))
    except PyMongoError:
        return None


# ---------------------------------------------------------------------------
# repair_notes (idempotent upsert keyed by repair_id)
# ---------------------------------------------------------------------------
def get_repair_note(repair_id: int):
    try:
        db = get_mongo_db()
        return _clean_doc(db.repair_notes.find_one({"repair_id": int(repair_id)}))
    except PyMongoError:
        return None


def upsert_repair_note(
    repair_id: int,
    device_model_id: int,
    fault_id: int,
    repairer_id: int,
    symptoms: list[str],
    diagnostic_steps: list[str],
    technician_tips: str | None,
    tags: list[str],
):
    """Idempotent upsert using repair_id as unique key (retries never duplicate)."""
    db = get_mongo_db()
    clean_tags = list(dict.fromkeys(t.strip().lower().replace(" ", "_") for t in tags if t and t.strip()))
    clean_symptoms = [s.strip() for s in symptoms if s and s.strip()]
    clean_steps = [s.strip() for s in diagnostic_steps if s and s.strip()]
    now = _now()
    db.repair_notes.update_one(
        {"repair_id": int(repair_id)},
        {
            "$set": {
                "device_model_id": int(device_model_id),
                "fault_id": int(fault_id),
                "repairer_id": int(repairer_id),
                "symptoms": clean_symptoms,
                "diagnostic_steps": clean_steps,
                "technician_tips": (technician_tips or "").strip() or None,
                "tags": clean_tags,
                "updated_at": now,
            },
            "$setOnInsert": {"recorded_at": now},
        },
        upsert=True,
    )
    return _clean_doc(db.repair_notes.find_one({"repair_id": int(repair_id)}))


def get_diagnostic_insights(device_model_id: int, fault_id: int, limit: int = 5):
    """Aggregate top diagnostic tags & common steps from MongoDB for a device + fault."""
    empty = {"device_model_id": device_model_id, "fault_id": fault_id, "notes_count": 0, "top_tags": [], "common_steps": []}
    try:
        db = get_mongo_db()
        match = {"device_model_id": int(device_model_id), "fault_id": int(fault_id)}
        notes_count = db.repair_notes.count_documents(match)
        if notes_count == 0:
            return empty
        tag_rows = list(db.repair_notes.aggregate([
            {"$match": match},
            {"$unwind": "$tags"},
            {"$group": {"_id": "$tags", "count": {"$sum": 1}}},
            {"$sort": {"count": -1, "_id": 1}},
            {"$limit": int(limit)},
        ]))
        step_rows = list(db.repair_notes.aggregate([
            {"$match": match},
            {"$unwind": "$diagnostic_steps"},
            {"$group": {"_id": "$diagnostic_steps", "count": {"$sum": 1}}},
            {"$sort": {"count": -1, "_id": 1}},
            {"$limit": int(limit)},
        ]))
        return {
            "device_model_id": int(device_model_id),
            "fault_id": int(fault_id),
            "notes_count": notes_count,
            "top_tags": [{"tag": r["_id"], "count": r["count"]} for r in tag_rows],
            "common_steps": [{"step": r["_id"], "count": r["count"]} for r in step_rows],
        }
    except PyMongoError:
        return empty


# ---------------------------------------------------------------------------
# repair_event_log (append-only lifecycle timeline keyed by request_id)
# ---------------------------------------------------------------------------
def log_event(request_id: int, stage: str, actor: str, repair_id: int | None = None, meta: dict | None = None):
    """Best-effort append of a timestamped lifecycle event after PostgreSQL commits."""
    try:
        db = get_mongo_db()
        event = {"stage": stage, "actor": actor, "at": _now()}
        if meta:
            event.update({k: v for k, v in meta.items() if v is not None})
        update_doc = {
            "$push": {"events": event},
            "$setOnInsert": {"created_at": _now()},
        }
        if repair_id is not None:
            update_doc["$set"] = {"repair_id": int(repair_id)}
        db.repair_event_log.update_one({"request_id": int(request_id)}, update_doc, upsert=True)
    except PyMongoError:
        # Best-effort by design: never fail a committed PostgreSQL transaction.
        pass


def get_event_log(request_id: int):
    try:
        db = get_mongo_db()
        doc = _clean_doc(db.repair_event_log.find_one({"request_id": int(request_id)}))
        return doc["events"] if doc and "events" in doc else []
    except PyMongoError:
        return []


# ---------------------------------------------------------------------------
# Two-key customer outcome verification (stored on repair_event_log)
# ---------------------------------------------------------------------------
def record_customer_outcome(
    request_id: int,
    repair_id: int,
    customer_id: int,
    status: str,
    note: str | None = None,
):
    """Record customer-side verification ('Confirmed' or 'Disputed') in MongoDB event log."""
    db = get_mongo_db()
    now = _now()
    clean_note = (note or "").strip() or None
    stage = "Outcome Confirmed" if status == "Confirmed" else "Outcome Disputed"
    actor = f"customer:{int(customer_id)}"
    event = {"stage": stage, "actor": actor, "at": now}
    if clean_note:
        event["note"] = clean_note
    outcome = {
        "status": status,
        "note": clean_note,
        "verified_at": now,
        "actor": actor,
    }
    db.repair_event_log.update_one(
        {"request_id": int(request_id)},
        {
            "$push": {"events": event},
            "$set": {"repair_id": int(repair_id), "customer_outcome": outcome},
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )
    return _clean_doc(outcome)


def get_customer_outcome(request_id: int):
    try:
        db = get_mongo_db()
        doc = _clean_doc(db.repair_event_log.find_one({"request_id": int(request_id)}, {"customer_outcome": 1}))
        return doc.get("customer_outcome") if doc else None
    except PyMongoError:
        return None


# ---------------------------------------------------------------------------
# repairer_external_signals (simulated external web reputation & KYC check)
# ---------------------------------------------------------------------------
def get_external_signals_map():
    try:
        db = get_mongo_db()
        rows = {}
        for doc in db.repairer_external_signals.find({}):
            c = _clean_doc(doc)
            if c and "repairer_id" in c:
                rows[int(c["repairer_id"])] = c
        return rows
    except PyMongoError:
        return {}


def get_external_signal(repairer_id: int):
    try:
        db = get_mongo_db()
        return _clean_doc(db.repairer_external_signals.find_one({"repairer_id": int(repairer_id)}))
    except PyMongoError:
        return None
