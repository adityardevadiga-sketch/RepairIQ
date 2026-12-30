"""Diagnosis -> customer decision -> repair (parts, completion, warranty) -> feedback."""
from fastapi import APIRouter, Depends, HTTPException
from ..auth import require
from ..db import get_db, q
from .. import mongo
from ..schemas import (CompleteRepair, Decision, DiagnosisCreate, FeedbackCreate, PartUse, StartRepair)
from .requests import _load, full

router = APIRouter(tags=["Diagnosis & repairs"])


def _diagnosis(db, diagnosis_id: int):
    row = q(db, """SELECT dg.diagnosis_id, dg.request_id, dg.customer_decision, rq.customer_id, rq.selected_repairer_id
                     FROM diagnoses dg JOIN repair_requests rq ON rq.request_id = dg.request_id
                    WHERE dg.diagnosis_id = %s""", (diagnosis_id,), one=True)
    if not row:
        raise HTTPException(404, "Diagnosis not found")
    return row


def _repair(db, repair_id: int):
    row = q(db, """SELECT r.repair_id, r.status, dg.request_id, rq.customer_id, rq.selected_repairer_id
                     FROM repairs r JOIN diagnoses dg ON dg.diagnosis_id = r.diagnosis_id
                     JOIN repair_requests rq ON rq.request_id = dg.request_id
                    WHERE r.repair_id = %s""", (repair_id,), one=True)
    if not row:
        raise HTTPException(404, "Repair not found")
    return row


def _own_repair(db, repair_id: int, user, role: str):
    """The repair, if it belongs to the signed-in repairer (or customer); otherwise act as if it does not exist."""
    row = _repair(db, repair_id)
    key = "selected_repairer_id" if role == "repairer" else "customer_id"
    if row[key] != user["id"]:
        raise HTTPException(404, "Repair not found")
    return row


# ---- repairer: diagnose ---------------------------------------------------------------
@router.post("/requests/{request_id}/diagnosis", status_code=201)
def create_diagnosis(request_id: int, body: DiagnosisCreate, user=Depends(require("repairer")), db=Depends(get_db)):
    req = _load(db, request_id, user)
    if req["status"] not in ("Repairer Selected", "Rejected"):
        raise HTTPException(409, f"A new diagnosis cannot be added while the request is '{req['status']}'")
    q(db, """INSERT INTO diagnoses (request_id, diagnosed_fault_id, estimated_cost, findings)
             VALUES (%s, %s, %s, %s)""", (request_id, body.diagnosed_fault_id, body.estimated_cost, body.findings.strip()))
    db.commit()
    mongo.log_event(request_id, "Diagnosed", f"repairer:{user['id']}", meta={"estimated_cost": body.estimated_cost})
    return full(db, request_id, user)


# ---- customer: approve or reject the estimate ---------------------------------------------
@router.post("/diagnoses/{diagnosis_id}/decision")
def decide(diagnosis_id: int, body: Decision, user=Depends(require("customer")), db=Depends(get_db)):
    dg = _diagnosis(db, diagnosis_id)
    if dg["customer_id"] != user["id"]:
        raise HTTPException(404, "Diagnosis not found")
    if dg["customer_decision"] != "Pending":
        raise HTTPException(409, f"You already {dg['customer_decision'].lower()} this estimate")
    q(db, "UPDATE diagnoses SET customer_decision = %s WHERE diagnosis_id = %s", (body.decision, diagnosis_id))
    db.commit()
    mongo.log_event(dg["request_id"], body.decision, f"customer:{user['id']}", meta={"diagnosis_id": diagnosis_id})
    return full(db, dg["request_id"], user)


# ---- repairer: start the repair, record parts, complete ------------------------------------------
@router.post("/diagnoses/{diagnosis_id}/start-repair", status_code=201)
def start_repair(diagnosis_id: int, body: StartRepair, user=Depends(require("repairer")), db=Depends(get_db)):
    dg = _diagnosis(db, diagnosis_id)
    if dg["selected_repairer_id"] != user["id"]:
        raise HTTPException(404, "Diagnosis not found")
    row = q(db, "INSERT INTO repairs (diagnosis_id, start_date, labour_cost) VALUES (%s, CURRENT_DATE, %s) RETURNING repair_id",
            (diagnosis_id, body.labour_cost), one=True)             # the trigger rejects diagnoses the customer has not approved
    db.commit()
    mongo.log_event(dg["request_id"], "Repair Started", f"repairer:{user['id']}",
                    repair_id=row["repair_id"], meta={"labour_cost": body.labour_cost})
    return full(db, dg["request_id"], user)


@router.post("/repairs/{repair_id}/parts")
def use_part(repair_id: int, body: PartUse, user=Depends(require("repairer")), db=Depends(get_db)):
    rp = _own_repair(db, repair_id, user, "repairer")
    if rp["status"] != "In Progress":
        raise HTTPException(409, "Parts can only be changed while the repair is in progress")
    part = q(db, "SELECT list_price FROM parts WHERE part_id = %s", (body.part_id,), one=True)
    if not part:
        raise HTTPException(404, "Part not found")
    unit = body.unit_cost if body.unit_cost is not None else part["list_price"]
    # Using the same part again adds to its quantity. Triggers deduct stock, check the model and refresh total_cost.
    q(db, """INSERT INTO repair_parts (repair_id, part_id, quantity, unit_cost_at_repair) VALUES (%s, %s, %s, %s)
             ON CONFLICT (repair_id, part_id) DO UPDATE
                SET quantity = repair_parts.quantity + EXCLUDED.quantity, unit_cost_at_repair = EXCLUDED.unit_cost_at_repair""",
      (repair_id, body.part_id, body.quantity, unit))
    return full(db, rp["request_id"], user)


@router.delete("/repairs/{repair_id}/parts/{part_id}")
def remove_part(repair_id: int, part_id: int, user=Depends(require("repairer")), db=Depends(get_db)):
    rp = _own_repair(db, repair_id, user, "repairer")
    if rp["status"] != "In Progress":
        raise HTTPException(409, "Parts can only be changed while the repair is in progress")
    gone = q(db, "DELETE FROM repair_parts WHERE repair_id = %s AND part_id = %s RETURNING part_id", (repair_id, part_id))
    if not gone:
        raise HTTPException(404, "That part is not part of this repair")
    return full(db, rp["request_id"], user)               # stock was returned to the shop by the trigger


@router.post("/repairs/{repair_id}/complete")
def complete_repair(repair_id: int, body: CompleteRepair, user=Depends(require("repairer")), db=Depends(get_db)):
    rp = _own_repair(db, repair_id, user, "repairer")
    if rp["status"] != "In Progress":
        raise HTTPException(409, "This repair is already completed")
    q(db, """UPDATE repairs SET status = 'Completed', completion_date = COALESCE(%s, CURRENT_DATE), repair_result = %s,
                    payment_status = %s, labour_cost = COALESCE(%s, labour_cost)
              WHERE repair_id = %s""",
      (body.completion_date, body.repair_result, body.payment_status, body.labour_cost, repair_id))
    if body.warranty_days > 0:
        q(db, """INSERT INTO warranties (repair_id, warranty_period_days, start_date, terms)
                 VALUES (%s, %s, (SELECT completion_date FROM repairs WHERE repair_id = %s), %s)""",
          (repair_id, body.warranty_days, repair_id, (body.warranty_terms or "").strip() or None))
    db.commit()
    mongo.log_event(rp["request_id"], "Completed", f"repairer:{user['id']}", repair_id=repair_id,
                    meta={"repair_result": body.repair_result, "payment_status": body.payment_status})
    return full(db, rp["request_id"], user)


@router.post("/repairs/{repair_id}/mark-paid")
def mark_paid(repair_id: int, user=Depends(require("repairer")), db=Depends(get_db)):
    """Record that a pending payment was collected. Nothing else about a completed repair can change."""
    rp = _own_repair(db, repair_id, user, "repairer")
    done = q(db, """UPDATE repairs SET payment_status = 'Paid'
                     WHERE repair_id = %s AND status = 'Completed' AND payment_status = 'Pending' RETURNING repair_id""", (repair_id,), one=True)
    if not done:
        raise HTTPException(409, "Only a completed repair with a pending payment can be marked as paid")
    db.commit()
    mongo.log_event(rp["request_id"], "Payment Received", f"repairer:{user['id']}", repair_id=repair_id)
    return full(db, rp["request_id"], user)


# ---- customer: feedback ---------------------------------------------------------------------------
@router.post("/repairs/{repair_id}/feedback", status_code=201)
def give_feedback(repair_id: int, body: FeedbackCreate, user=Depends(require("customer")), db=Depends(get_db)):
    rp = _own_repair(db, repair_id, user, "customer")
    if rp["status"] != "Completed":
        raise HTTPException(409, "Feedback can be given once the repair is completed")
    q(db, "INSERT INTO feedback (repair_id, rating, comments) VALUES (%s, %s, %s)",
      (repair_id, body.rating, (body.comments or "").strip() or None))
    db.commit()
    mongo.log_event(rp["request_id"], "Feedback Given", f"customer:{user['id']}", repair_id=repair_id,
                    meta={"rating": body.rating})
    return full(db, rp["request_id"], user)
