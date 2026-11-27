from fastapi import APIRouter, Depends, HTTPException
from ..auth import current_user, require
from ..db import get_db, q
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


@router.post("/requests", status_code=201)
def create_request(body: RequestCreate, user=Depends(require("customer")), db=Depends(get_db)):
    row = q(db, """INSERT INTO repair_requests (customer_id, device_model_id, reported_fault_id, preferred_location_id,
                                                device_serial_no, problem_description)
                   VALUES (%s, %s, %s, %s, %s, %s) RETURNING request_id""",
            (user["id"], body.device_model_id, body.reported_fault_id, body.preferred_location_id,
             (body.device_serial_no or "").strip() or None, body.problem_description.strip()), one=True)
    return _load(db, row["request_id"], user)


@router.get("/requests")
def list_requests(user=Depends(current_user), db=Depends(get_db)):
    """Customers see their own requests; repairers see requests that selected their shop."""
    col = "rq.customer_id" if user["role"] == "customer" else "rq.selected_repairer_id"
    return q(db, DETAIL_SQL + f" WHERE {col} = %s ORDER BY rq.request_id DESC", (user["id"],))


@router.get("/requests/{request_id}")
def get_request(request_id: int, user=Depends(current_user), db=Depends(get_db)):
    return _load(db, request_id, user)


@router.get("/requests/{request_id}/repairers")
def match_repairers(request_id: int, fault_id: int | None = None, user=Depends(require("customer")), db=Depends(get_db)):
    """find_repairers() for this request's device model, fault (reported one unless fault_id is given) and preferred area."""
    req = _load(db, request_id, user)
    return q(db, "SELECT * FROM find_repairers(%s, %s, %s)",
             (req["device_model_id"], fault_id or req["reported_fault_id"], req["preferred_location_id"]))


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
    return _load(db, request_id, user)
