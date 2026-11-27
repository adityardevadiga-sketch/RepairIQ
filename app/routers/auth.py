from fastapi import APIRouter, Depends, HTTPException
from ..auth import current_user, make_token
from ..db import get_db, q
from ..schemas import CustomerRegister, Login, RepairerRegister

router = APIRouter(prefix="/auth", tags=["Auth"])
# Passwords are hashed and checked inside PostgreSQL (pgcrypto bcrypt), the same way the seed data was created.


def _session(user_id: int, role: str, name: str):
    return {"token": make_token(user_id, role), "user": {"id": user_id, "role": role, "name": name}}


@router.post("/register/customer", status_code=201)
def register_customer(body: CustomerRegister, db=Depends(get_db)):
    row = q(db, """INSERT INTO customers (name, phone, email, password_hash, location_id)
                   VALUES (%s, %s, lower(%s), crypt(%s, gen_salt('bf')), %s) RETURNING customer_id""",
            (body.name.strip(), body.phone, body.email, body.password, body.location_id), one=True)
    return _session(row["customer_id"], "customer", body.name.strip())


@router.post("/register/repairer", status_code=201)
def register_repairer(body: RepairerRegister, db=Depends(get_db)):
    row = q(db, """INSERT INTO repairers (shop_name, technician_name, phone, email, password_hash,
                                          specialization, experience_years, location_id)
                   VALUES (%s, %s, %s, lower(%s), crypt(%s, gen_salt('bf')), %s, %s, %s) RETURNING repairer_id""",
            (body.shop_name.strip(), body.name.strip(), body.phone, body.email, body.password,
             body.specialization, body.experience_years, body.location_id), one=True)
    return _session(row["repairer_id"], "repairer", body.shop_name.strip())


@router.post("/login")
def login(body: Login, db=Depends(get_db)):
    if body.role == "customer":
        sql = """SELECT customer_id AS id, name FROM customers
                 WHERE email = lower(%s) AND password_hash = crypt(%s, password_hash)"""
    else:
        sql = """SELECT repairer_id AS id, shop_name AS name FROM repairers
                 WHERE email = lower(%s) AND password_hash = crypt(%s, password_hash)"""
    row = q(db, sql, (body.email.strip(), body.password), one=True)
    if not row:
        raise HTTPException(401, "Incorrect email or password")
    return _session(row["id"], body.role, row["name"])


@router.get("/me")
def me(user=Depends(current_user), db=Depends(get_db)):
    if user["role"] == "customer":
        row = q(db, """SELECT c.customer_id AS id, c.name, c.phone, c.email, l.area, l.city
                       FROM customers c JOIN locations l ON l.location_id = c.location_id WHERE c.customer_id = %s""",
                (user["id"],), one=True)
    else:
        row = q(db, """SELECT r.repairer_id AS id, r.shop_name AS name, r.technician_name, r.phone, r.email,
                              r.specialization, r.experience_years, l.area, l.city
                       FROM repairers r JOIN locations l ON l.location_id = r.location_id WHERE r.repairer_id = %s""",
                (user["id"],), one=True)
    if not row:
        raise HTTPException(401, "Account no longer exists")
    return {"role": user["role"], **row}
