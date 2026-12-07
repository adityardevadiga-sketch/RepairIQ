"""MongoDB-backed endpoints: device specs, technician repair notes, event logs & diagnostic tags."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.errors import PyMongoError
from ..auth import current_user, require
from ..db import get_db, q
from .. import mongo
from ..schemas import OutcomeVerification, RepairNoteCreate
from .requests import _load
from .repairs import _own_repair

router = APIRouter(tags=["NoSQL (MongoDB)"])


@router.get("/device-models/{device_model_id}/specs")
def device_specs(device_model_id: int, db=Depends(get_db)):
    """Category-specific hardware specifications stored in MongoDB device_specs."""
    exists = q(db, "SELECT device_model_id, category, brand, model_name, release_year FROM device_models WHERE device_model_id = %s",
               (device_model_id,), one=True)
    if not exists:
        raise HTTPException(404, "Device model not found")
    spec = mongo.get_device_spec(device_model_id)
    if not spec:
        return {**exists, "specs": {}, "repairability_notes": None}
    return {**exists, **spec}


@router.get("/requests/{request_id}/events")
def request_events(request_id: int, user=Depends(current_user), db=Depends(get_db)):
    """Timestamped lifecycle event log for a request from MongoDB repair_event_log."""
    _load(db, request_id, user)
    return {"request_id": request_id, "events": mongo.get_event_log(request_id)}


@router.get("/repairs/{repair_id}/notes")
def get_repair_notes(repair_id: int, user=Depends(current_user), db=Depends(get_db)):
    """Technician repair note from MongoDB repair_notes (visible to the customer and assigned repairer)."""
    _own_repair(db, repair_id, user, user["role"])
    note = mongo.get_repair_note(repair_id)
    if not note:
        raise HTTPException(404, "No technician notes recorded for this repair yet")
    return note


@router.post("/repairs/{repair_id}/notes")
def save_repair_notes(repair_id: int, body: RepairNoteCreate, user=Depends(require("repairer")), db=Depends(get_db)):
    """Idempotently save/update technician notes in MongoDB using repair_id as unique key."""
    _own_repair(db, repair_id, user, "repairer")
    meta = q(db, """SELECT rq.device_model_id, dg.diagnosed_fault_id AS fault_id, rq.selected_repairer_id AS repairer_id,
                           dg.request_id
                      FROM repairs r
                      JOIN diagnoses dg ON dg.diagnosis_id = r.diagnosis_id
                      JOIN repair_requests rq ON rq.request_id = dg.request_id
                     WHERE r.repair_id = %s""", (repair_id,), one=True)
    try:
        note = mongo.upsert_repair_note(
            repair_id=repair_id,
            device_model_id=meta["device_model_id"],
            fault_id=meta["fault_id"],
            repairer_id=meta["repairer_id"],
            symptoms=body.symptoms,
            diagnostic_steps=body.diagnostic_steps,
            technician_tips=body.technician_tips,
            tags=body.tags,
        )
        mongo.log_event(meta["request_id"], "Notes Updated", f"repairer:{user['id']}", repair_id=repair_id,
                        meta={"tag_count": len(note["tags"])})
        return note
    except PyMongoError:
        raise HTTPException(503, "MongoDB is currently unavailable")


@router.get("/analytics/diagnostic-tags")
def diagnostic_tags(
    device_model_id: int,
    fault_id: int,
    limit: int = Query(5, ge=1, le=20),
    user=Depends(current_user),
    db=Depends(get_db),
):
    """Most common technician diagnostic tags and steps from MongoDB for a device model & fault."""
    ok = q(db, "SELECT 1 FROM device_models dm, faults ft WHERE dm.device_model_id = %s AND ft.fault_id = %s",
           (device_model_id, fault_id), one=True)
    if not ok:
        raise HTTPException(404, "Unknown device model or fault")
    return mongo.get_diagnostic_insights(device_model_id, fault_id, limit=limit)


@router.post("/repairs/{repair_id}/verify-outcome")
def verify_repair_outcome(
    repair_id: int,
    body: OutcomeVerification,
    user=Depends(require("customer")),
    db=Depends(get_db),
):
    """Two-key customer outcome verification ('Confirmed' or 'Disputed') logged in MongoDB."""
    rp = _own_repair(db, repair_id, user, "customer")
    if rp["status"] != "Completed":
        raise HTTPException(409, "Outcome can only be verified after completion")
    try:
        outcome = mongo.record_customer_outcome(rp["request_id"], repair_id, user["id"], body.status, body.note)
        return {
            "repair_id": repair_id,
            "customer_outcome": outcome,
            "event_log": mongo.get_event_log(rp["request_id"]),
        }
    except PyMongoError:
        raise HTTPException(503, "MongoDB is currently unavailable")
