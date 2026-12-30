from fastapi import APIRouter, Depends, HTTPException
from ..auth import current_user, require
from ..db import get_db, q
from .. import mongo
from ..schemas import RequestCreate, SelectRepairer

router = APIRouter(tags=["Repair requests"])

DETAIL_SQL = """
SELECT rq.request_id, rq.status, rq.request_date, rq.device_serial_no, rq.problem_description,
       rq.customer_id, c.name AS customer_name,
       dm.device_model_id, dm.category AS device_category, dm.brand || ' ' || dm.model_name AS device,
       f.fault_id AS reported_fault_id, f.fault_name AS reported_fault,
       l.location_id AS preferred_location_id, l.area AS preferred_area,
       rq.selected_repairer_id, rp.shop_name AS selected_shop
  FROM repair_requests rq
  JOIN customers c      ON c.customer_id = rq.customer_id
  JOIN device_models dm ON dm.device_model_id = rq.device_model_id
  JOIN faults f         ON f.fault_id = rq.reported_fault_id
  JOIN locations l      ON l.location_id = rq.preferred_location_id
  LEFT JOIN repairers rp ON rp.repairer_id = rq.selected_repairer_id
"""


def _load(db, request_id: int, user):
    """Fetch a request the signed-in user is allowed to see (its customer, or its selected repairer)."""
    row = q(db, DETAIL_SQL + " WHERE rq.request_id = %s", (request_id,), one=True)
    if not row:
        raise HTTPException(404, "Request not found")
    owner = user["role"] == "customer" and row["customer_id"] == user["id"]
    assigned = user["role"] == "repairer" and row["selected_repairer_id"] == user["id"]
    if not (owner or assigned):
        raise HTTPException(404, "Request not found")
    return row


def full(db, request_id: int, user):
    """Request detail plus its diagnoses, repair (with warranty and feedback) and parts used."""
    row = _load(db, request_id, user)
    row["diagnoses"] = q(db, """SELECT dg.diagnosis_id, dg.diagnosed_fault_id, f.fault_name AS diagnosed_fault, dg.estimated_cost,
                                       dg.findings, dg.diagnosis_date, dg.customer_decision
                                  FROM diagnoses dg JOIN faults f ON f.fault_id = dg.diagnosed_fault_id
                                 WHERE dg.request_id = %s ORDER BY dg.diagnosis_id""", (request_id,))
    row["repair"] = q(db, """SELECT r.repair_id, r.diagnosis_id, r.status, r.start_date, r.completion_date, r.labour_cost, r.total_cost,
                                    r.payment_status, r.repair_result, w.warranty_period_days, w.end_date AS warranty_end,
                                    w.terms AS warranty_terms, fb.rating AS feedback_rating, fb.comments AS feedback_comments
                               FROM repairs r JOIN diagnoses dg ON dg.diagnosis_id = r.diagnosis_id
                               LEFT JOIN warranties w ON w.repair_id = r.repair_id
                               LEFT JOIN feedback fb ON fb.repair_id = r.repair_id
                              WHERE dg.request_id = %s""", (request_id,), one=True)
    row["repair_parts"] = q(db, """SELECT rp.part_id, p.part_name, rp.quantity, rp.unit_cost_at_repair
                                     FROM repair_parts rp JOIN parts p ON p.part_id = rp.part_id
                                    WHERE rp.repair_id = %s ORDER BY p.part_name""", (row["repair"]["repair_id"],)) if row["repair"] else []
    row["device_specs"] = mongo.get_device_spec(row["device_model_id"])
    row["repair_note"] = mongo.get_repair_note(row["repair"]["repair_id"]) if row["repair"] else None
    row["event_log"] = mongo.get_event_log(request_id)
    row["customer_outcome"] = mongo.get_customer_outcome(request_id)
    return row


@router.post("/requests", status_code=201)
def create_request(body: RequestCreate, user=Depends(require("customer")), db=Depends(get_db)):
    row = q(db, """INSERT INTO repair_requests (customer_id, device_model_id, reported_fault_id, preferred_location_id,
                                                device_serial_no, problem_description)
                   VALUES (%s, %s, %s, %s, %s, %s) RETURNING request_id""",
            (user["id"], body.device_model_id, body.reported_fault_id, body.preferred_location_id,
             (body.device_serial_no or "").strip() or None, body.problem_description.strip()), one=True)
    db.commit()
    mongo.log_event(row["request_id"], "Submitted", f"customer:{user['id']}")
    return _load(db, row["request_id"], user)


@router.get("/requests")
def list_requests(user=Depends(current_user), db=Depends(get_db)):
    """Customers see their own requests; repairers see requests that selected their shop."""
    col = "rq.customer_id" if user["role"] == "customer" else "rq.selected_repairer_id"
    return q(db, DETAIL_SQL + f" WHERE {col} = %s ORDER BY rq.request_date DESC, rq.request_id DESC", (user["id"],))


@router.get("/requests/{request_id}")
def get_request(request_id: int, user=Depends(current_user), db=Depends(get_db)):
    return full(db, request_id, user)


@router.get("/requests/{request_id}/repairers")
def match_repairers(request_id: int, fault_id: int | None = None, user=Depends(require("customer")), db=Depends(get_db)):
    """find_repairers() for this request's device model, fault and preferred area, enriched with MongoDB tags."""
    req = _load(db, request_id, user)
    target_fault = fault_id or req["reported_fault_id"]
    rows = q(db, "SELECT * FROM find_repairers(%s, %s, %s)",
             (req["device_model_id"], target_fault, req["preferred_location_id"]))
    insights = mongo.get_diagnostic_insights(req["device_model_id"], target_fault, limit=5)
    common_tags = [t["tag"] for t in insights["top_tags"]]
    common_steps = [s["step"] for s in insights["common_steps"][:3]]
    audit_map = {a["repairer_id"]: a for a in q(db, "SELECT * FROM repairer_trust_audit")}
    ext_map = mongo.get_external_signals_map()
    out = []
    for r in rows:
        item = dict(r)
        rid = item["repairer_id"]
        aud = audit_map.get(rid, {})
        ext = ext_map.get(rid)
        item["common_tags"] = common_tags
        item["common_steps"] = common_steps
        item["trust_status"] = aud.get("trust_status", "Verified")
        item["bounce_back_count"] = aud.get("bounce_back_count", 0)
        item["avg_quote_drift_pct"] = aud.get("avg_quote_drift_pct", 0.0)
        item["osm_verified"] = bool(ext and ext.get("osm_verified")) if ext else False
        item["osm_url"] = ext.get("osm_url") if ext else None
        item["osm_website"] = ext.get("osm_website") if ext else None
        item["google_maps_url"] = ext.get("google_maps_url") if ext else None
        item["google_rating"] = ext.get("google_rating") if ext else None
        item["google_review_count"] = ext.get("google_review_count") if ext else None
        item["google_source"] = ext.get("google_source") if ext else None
        item["divergence_alert"] = bool(
            aud.get("bounce_back_count", 0) > 0
            or bool(ext and ext.get("osm_node_id") and ext.get("osm_checked") and not ext.get("osm_verified", False))
            or (ext and ext.get("google_rating") is not None and float(ext["google_rating"]) < 3.6)
        )
        out.append(item)
    return out


@router.post("/requests/{request_id}/select-repairer")
def select_repairer(request_id: int, body: SelectRepairer, user=Depends(require("customer")), db=Depends(get_db)):
    req = _load(db, request_id, user)
    if req["status"] not in ("Submitted", "Repairer Selected"):
        raise HTTPException(409, f"The repairer can no longer be changed (status: {req['status']})")
    rp = q(db, "SELECT specialization FROM repairers WHERE repairer_id = %s", (body.repairer_id,), one=True)
    if not rp:
        raise HTTPException(404, "Repairer not found")
    if rp["specialization"] not in ("Both", req["device_category"]):
        raise HTTPException(400, f"This repairer does not repair {req['device_category']}s")
    q(db, "UPDATE repair_requests SET selected_repairer_id = %s, status = 'Repairer Selected' WHERE request_id = %s",
      (body.repairer_id, request_id))
    db.commit()
    mongo.log_event(request_id, "Repairer Selected", f"customer:{user['id']}", meta={"repairer_id": body.repairer_id})
    return _load(db, request_id, user)
