from fastapi import APIRouter, Depends
from ..auth import require
from ..db import get_db, q
from ..schemas import Restock

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("")
def my_inventory(user=Depends(require("repairer")), db=Depends(get_db)):
    """The signed-in shop's stock."""
    return q(db, """SELECT i.part_id, p.part_name, p.part_category, dm.model_name AS for_model, p.list_price, i.quantity
                      FROM inventory i JOIN parts p ON p.part_id = i.part_id
                      LEFT JOIN device_models dm ON dm.device_model_id = p.device_model_id
                     WHERE i.repairer_id = %s ORDER BY p.part_category, p.part_name""", (user["id"],))


@router.post("/restock")
def restock(body: Restock, user=Depends(require("repairer")), db=Depends(get_db)):
    """Add stock of a part (starts stocking it if the shop did not have it)."""
    return q(db, """INSERT INTO inventory (repairer_id, part_id, quantity) VALUES (%s, %s, %s)
                    ON CONFLICT (repairer_id, part_id) DO UPDATE SET quantity = inventory.quantity + EXCLUDED.quantity
                    RETURNING part_id, quantity""", (user["id"], body.part_id, body.quantity), one=True)
