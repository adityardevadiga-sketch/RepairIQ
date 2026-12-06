import psycopg2
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .db import get_db, q
from . import mongo
from .routers import analytics, auth, catalog, inventory, nosql, repairs, requests

app = FastAPI(title="RepairIQ API", version="0.4.0",
              description="Repair History & Service Intelligence Database: hybrid PostgreSQL + MongoDB API.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(requests.router)
app.include_router(repairs.router)
app.include_router(inventory.router)
app.include_router(analytics.router)
app.include_router(nosql.router)


UNIQUE_MESSAGES = {
    "customers_email_key": "This email is already registered",
    "repairers_email_key": "This email is already registered",
    "repairs_diagnosis_id_key": "A repair has already been started for this diagnosis",
    "feedback_repair_id_key": "Feedback has already been given for this repair",
    "warranties_repair_id_key": "A warranty already exists for this repair",
}
RULE_MESSAGES = {
    "inventory_quantity_check": "Not enough stock of this part",
    "chk_completion_after_start": "The completion date cannot be before the start date",
    "chk_completed_has_outcome": "A completed repair needs a completion date and a result",
    "feedback_rating_check": "The rating must be between 1 and 5",
}


@app.exception_handler(psycopg2.Error)
async def database_error(_: Request, exc: psycopg2.Error):
    """Turn database rule violations (constraints and triggers) into clear 4xx answers."""
    diag = getattr(exc, "diag", None)
    code = getattr(exc, "pgcode", "") or ""
    constraint = getattr(diag, "constraint_name", "") or ""
    if code == "23505":
        return JSONResponse({"detail": UNIQUE_MESSAGES.get(constraint, "This record already exists")}, 409)
    if code == "23503":
        return JSONResponse({"detail": "Invalid reference to a related record (check the ids sent)"}, 400)
    if code == "23514":
        return JSONResponse({"detail": RULE_MESSAGES.get(constraint, f"A data rule was violated ({constraint})")}, 400)
    if code == "P0001":       # raised on purpose by our triggers, the messages are safe to show
        return JSONResponse({"detail": getattr(diag, "message_primary", None) or "Rule violated"}, 400)
    return JSONResponse({"detail": "Database error"}, 500)


@app.get("/health", tags=["System"])
def health(db=Depends(get_db)):
    return {
        "status": "ok",
        "requests_in_database": q(db, "SELECT count(*) AS n FROM repair_requests", one=True)["n"],
        "mongodb": mongo.mongo_status(),
    }
