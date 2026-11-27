from fastapi import APIRouter, Depends
from ..db import get_db, q

router = APIRouter(tags=["Catalog"])


@router.get("/locations")
def locations(db=Depends(get_db)):
    return q(db, "SELECT location_id, city, area, pincode, state FROM locations ORDER BY city, area")


@router.get("/device-models")
def device_models(category: str | None = None, db=Depends(get_db)):
    return q(db, """SELECT device_model_id, category, brand, model_name, release_year FROM device_models
                    WHERE (%s::text IS NULL OR category = %s) ORDER BY category, brand, model_name""", (category, category))


@router.get("/faults")
def faults(db=Depends(get_db)):
    return q(db, "SELECT fault_id, fault_category, fault_name, description FROM faults ORDER BY fault_category, fault_name")


@router.get("/parts")
def parts(device_model_id: int | None = None, db=Depends(get_db)):
    """All parts, or the parts that fit one device model (model-specific plus universal parts)."""
    return q(db, """SELECT p.part_id, p.part_name, p.part_category, dm.model_name AS for_model, p.supplier_name, p.list_price
                      FROM parts p LEFT JOIN device_models dm ON dm.device_model_id = p.device_model_id
                     WHERE (%s::int IS NULL OR p.device_model_id IS NULL OR p.device_model_id = %s)
                     ORDER BY p.part_category, p.part_name""", (device_model_id, device_model_id))
