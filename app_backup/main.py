import psycopg2
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .db import get_db, q
from .routers import auth, catalog, requests

app = FastAPI(title="RepairIQ API", version="0.1.0",
              description="Repair History & Service Intelligence Database: customers, repairers, requests and matching.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(requests.router)


@app.exception_handler(psycopg2.Error)
async def database_error(_: Request, exc: psycopg2.Error):
    """Turn database rule violations (constraints and triggers) into clear 4xx answers."""
    code = getattr(exc, "pgcode", "") or ""
    detail = getattr(getattr(exc, "diag", None), "message_primary", None) or "Database error"
    if code == "23505":
        return JSONResponse({"detail": "This record already exists (for example the email is already registered)"}, 409)
    if code == "23503":
        return JSONResponse({"detail": "Invalid reference to a related record (check the ids sent)"}, 400)
    if code == "23514":
        return JSONResponse({"detail": f"A data rule was violated: {getattr(exc.diag, 'constraint_name', '')}"}, 400)
    if code == "P0001":       # raised on purpose by our triggers, messages are safe to show
        return JSONResponse({"detail": detail}, 400)
    return JSONResponse({"detail": "Database error"}, 500)


@app.get("/health", tags=["System"])
def health(db=Depends(get_db)):
    return {"status": "ok", "requests_in_database": q(db, "SELECT count(*) AS n FROM repair_requests", one=True)["n"]}
