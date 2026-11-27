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
