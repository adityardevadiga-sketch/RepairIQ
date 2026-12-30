"""Analytics endpoints: the SQL views from schema.sql exposed as JSON, plus a cost estimator and a shop dashboard."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from ..auth import current_user, require
from ..db import get_db, q
from .. import external_sync, mongo

router = APIRouter(prefix="/analytics", tags=["Analytics"])
Order = Literal["asc", "desc"]
MIN_GOOGLE_REVIEWS = 30


@router.get("/repairers")
def repairer_ranking(area: str | None = Query(None, description="Filter by area, e.g. Koramangala"),
                     min_repairs: int = Query(0, ge=0),
                     sort: Literal["repairs_completed", "success_rate_pct", "avg_total_cost", "avg_days", "avg_rating"] = "repairs_completed",
                     order: Order = "desc", limit: int = Query(50, ge=1, le=200),
                     user=Depends(current_user), db=Depends(get_db)):
    """View repairer_performance: repairs completed, success rate, average cost, average time and average rating."""
    return q(db, f"""SELECT * FROM repairer_performance
                      WHERE (%s::text IS NULL OR area ILIKE %s) AND repairs_completed >= %s
                      ORDER BY {sort} {order} NULLS LAST, repairer_id LIMIT %s""", (area, area, min_repairs, limit))


@router.get("/repairers/{repairer_id}")
def repairer_profile(repairer_id: int, user=Depends(current_user), db=Depends(get_db)):
    """One repairer: performance, results by fault category and the spread of customer ratings."""
    perf = q(db, """SELECT p.*, r.specialization, r.experience_years FROM repairer_performance p
                    JOIN repairers r ON r.repairer_id = p.repairer_id WHERE p.repairer_id = %s""", (repairer_id,), one=True)
    if not perf:
        raise HTTPException(404, "Repairer not found")
    perf["by_fault_category"] = q(db, """
        SELECT ft.fault_category, COUNT(*) AS repairs, ROUND(AVG(f.success_score) * 100, 1) AS success_rate_pct,
               ROUND(AVG(f.total_cost), 2) AS avg_cost, ROUND(AVG(f.days_taken), 1) AS avg_days
          FROM repair_facts f JOIN faults ft ON ft.fault_id = f.fault_id
         WHERE f.repairer_id = %s GROUP BY ft.fault_category ORDER BY repairs DESC, ft.fault_category""", (repairer_id,))
    perf["rating_distribution"] = q(db, """
        SELECT fb.rating, COUNT(*) AS n FROM feedback fb JOIN repair_facts f ON f.repair_id = fb.repair_id
         WHERE f.repairer_id = %s GROUP BY fb.rating ORDER BY fb.rating DESC""", (repairer_id,))
    return perf


@router.get("/device-fault-stats")
def device_fault_stats(device_model_id: int | None = None, fault_id: int | None = None,
                       min_repairs: int = Query(1, ge=1), limit: int = Query(50, ge=1, le=200),
                       user=Depends(current_user), db=Depends(get_db)):
    """View device_fault_stats: for each device model and fault, how many repairs, the average cost and time, and the success rate."""
    return q(db, """SELECT * FROM device_fault_stats
                     WHERE (%s::int IS NULL OR device_model_id = %s) AND (%s::int IS NULL OR fault_id = %s) AND repairs >= %s
                     ORDER BY repairs DESC, brand, model_name, fault_name LIMIT %s""",
             (device_model_id, device_model_id, fault_id, fault_id, min_repairs, limit))


@router.get("/average-cost")
def average_cost(device_category: Literal["Smartphone", "Laptop"] | None = None, fault_category: str | None = None,
                 user=Depends(current_user), db=Depends(get_db)):
    """View average_repair_cost: labour and total cost by device category and fault category."""
    return q(db, """SELECT * FROM average_repair_cost
                     WHERE (%s::text IS NULL OR device_category = %s) AND (%s::text IS NULL OR fault_category = %s)
                     ORDER BY device_category, avg_total DESC""", (device_category, device_category, fault_category, fault_category))


@router.get("/common-failures")
def common_failures(device_model_id: int | None = None, top: int = Query(5, ge=1, le=18),
                    user=Depends(current_user), db=Depends(get_db)):
    """View common_device_failures: the most frequent faults of each device model (ties share a rank)."""
    return q(db, """SELECT device_model_id, brand, model_name, fault_name, repairs, failure_rank FROM common_device_failures
                     WHERE (%s::int IS NULL OR device_model_id = %s) AND failure_rank <= %s
                     ORDER BY device_model_id, failure_rank, fault_name""", (device_model_id, device_model_id, top))


@router.get("/spare-parts")
def spare_parts(part_category: str | None = None,
                sort: Literal["units_used", "parts_revenue", "repairs_using", "units_in_stock"] = "units_used",
                limit: int = Query(25, ge=1, le=100), user=Depends(require("repairer")), db=Depends(get_db)):
    """View spare_part_usage (repairers only): how much each part is used and how much stock exists across shops."""
    return q(db, f"""SELECT * FROM spare_part_usage WHERE (%s::text IS NULL OR part_category = %s)
                      ORDER BY {sort} DESC, part_id LIMIT %s""", (part_category, part_category, limit))


@router.get("/estimate")
def estimate(device_model_id: int, fault_id: int, user=Depends(current_user), db=Depends(get_db)):
    """What to expect for a device model and fault, from all completed repairs: cost range, time and success rate."""
    info = q(db, """SELECT dm.brand || ' ' || dm.model_name AS device, ft.fault_name FROM device_models dm, faults ft
                    WHERE dm.device_model_id = %s AND ft.fault_id = %s""", (device_model_id, fault_id), one=True)
    if not info:
        raise HTTPException(404, "Unknown device model or fault")
    stats = q(db, """
        SELECT COUNT(*) AS repairs, COUNT(DISTINCT repairer_id) AS repairers,
               ROUND(AVG(total_cost), 2) AS avg_cost, ROUND(MIN(total_cost), 2) AS min_cost, ROUND(MAX(total_cost), 2) AS max_cost,
               ROUND((percentile_cont(0.25) WITHIN GROUP (ORDER BY total_cost))::numeric, 2) AS typical_low,
               ROUND((percentile_cont(0.75) WITHIN GROUP (ORDER BY total_cost))::numeric, 2) AS typical_high,
               ROUND(AVG(days_taken), 1) AS avg_days, ROUND(AVG(success_score) * 100, 1) AS success_rate_pct
          FROM repair_facts WHERE device_model_id = %s AND fault_id = %s""", (device_model_id, fault_id), one=True)
    return {**info, **stats}


@router.get("/my-shop")
def my_shop(low_stock_at: int = Query(2, ge=0, le=100), user=Depends(require("repairer")), db=Depends(get_db)):
    """Dashboard for the signed-in repairer."""
    rid = user["id"]
    perf = q(db, "SELECT * FROM repairer_performance WHERE repairer_id = %s", (rid,), one=True)
    if not perf:
        raise HTTPException(401, "Account no longer exists")
    money = q(db, """SELECT COALESCE(SUM(r.total_cost) FILTER (WHERE r.payment_status = 'Paid'), 0)    AS revenue_collected,
                            COALESCE(SUM(r.total_cost) FILTER (WHERE r.payment_status = 'Pending'), 0) AS payment_outstanding
                       FROM repairs r JOIN diagnoses d ON d.diagnosis_id = r.diagnosis_id
                       JOIN repair_requests rq ON rq.request_id = d.request_id
                      WHERE rq.selected_repairer_id = %s AND r.status = 'Completed'""", (rid,), one=True)
    pipeline = {r["status"]: r["n"] for r in q(db, """SELECT status, COUNT(*) AS n FROM repair_requests
                                                       WHERE selected_repairer_id = %s GROUP BY status""", (rid,))}
    return {
        "shop": perf, **money,
        "pipeline": {s: pipeline.get(s, 0) for s in ("Repairer Selected", "Diagnosed", "Approved", "Rejected", "Completed")},
        "monthly": q(db, """WITH done AS (SELECT date_trunc('month', completion_date) AS m, total_cost FROM repair_facts WHERE repairer_id = %s),
                                 months AS (SELECT generate_series(GREATEST(min(m), date_trunc('month', CURRENT_DATE) - INTERVAL '11 months'),
                                                                   date_trunc('month', CURRENT_DATE), INTERVAL '1 month') AS m FROM done)
                            SELECT to_char(months.m, 'YYYY-MM') AS month, COUNT(done.m) AS repairs, COALESCE(SUM(done.total_cost), 0) AS revenue
                              FROM months LEFT JOIN done ON done.m = months.m
                             GROUP BY months.m ORDER BY months.m""", (rid,)),
        "top_faults": q(db, """SELECT ft.fault_name, COUNT(*) AS repairs, ROUND(AVG(f.success_score) * 100, 1) AS success_rate_pct,
                                      ROUND(AVG(f.total_cost), 2) AS avg_cost
                                 FROM repair_facts f JOIN faults ft ON ft.fault_id = f.fault_id WHERE f.repairer_id = %s
                                GROUP BY ft.fault_name ORDER BY repairs DESC, ft.fault_name LIMIT 5""", (rid,)),
        "low_stock": q(db, """SELECT p.part_id, p.part_name, dm.model_name AS for_model, i.quantity
                                FROM inventory i JOIN parts p ON p.part_id = i.part_id
                                LEFT JOIN device_models dm ON dm.device_model_id = p.device_model_id
                               WHERE i.repairer_id = %s AND i.quantity <= %s ORDER BY i.quantity, p.part_name LIMIT 10""", (rid, low_stock_at)),
    }


@router.post("/sync-external")
def sync_external(user=Depends(current_user), db=Depends(get_db)):
    """Fetch live OpenStreetMap shop nodes (and live Google Places ratings if GOOGLE_PLACES_API_KEY is set)."""
    return external_sync.sync_external_signals(db)


@router.get("/trust-audit")
def trust_audit(user=Depends(current_user), db=Depends(get_db)):
    """Anti-gaming trust audit merging PostgreSQL behavioral signals with live OpenStreetMap / Google web data."""
    rows = q(
        db,
        """SELECT t.*, p.avg_rating
             FROM repairer_trust_audit t
             JOIN repairer_performance p ON p.repairer_id = t.repairer_id
            ORDER BY t.repairer_id""",
    )
    ext_map = mongo.get_external_signals_map()
    enriched = []
    for row in rows:
        item = dict(row)
        rid = item["repairer_id"]
        ext = ext_map.get(rid)
        n = item["repairs_completed"] or 0
        alpha = n / (n + 10.0)
        google_rating = ext.get("google_rating") if ext else None
        has_google = bool(ext and ext.get("google_source") in ("google_places_api_live", "google_maps_manual") and google_rating is not None)
        # a handful of reviews is too little evidence to judge or flag a shop
        if has_google and (ext.get("google_review_count") or 0) < MIN_GOOGLE_REVIEWS:
            has_google = False
        bayes_pct = float(item["bayesian_success_pct"])
        if has_google:
            external_prior_pct = round((float(google_rating) / 5.0) * 100.0, 1)
            blended = round((1.0 - alpha) * external_prior_pct + alpha * bayes_pct, 1)
        else:
            external_prior_pct = None
            blended = bayes_pct
        avg_rat = float(item["avg_rating"]) if item["avg_rating"] is not None else None
        divergence = (
            round(abs(avg_rat - float(google_rating)), 2)
            if (has_google and avg_rat is not None)
            else None
        )
        osm_verified = bool(ext and ext.get("osm_verified"))
        alert = bool(
            (divergence is not None and divergence >= 0.8)
            or item["bounce_back_count"] > 0
            or item["suspicious_repairs"] >= 2
            or float(item["avg_quote_drift_pct"] or 0) > 15.0
            or bool(ext and ext.get("osm_node_id") and ext.get("osm_checked") and not osm_verified)   # a mapped shop vanished from OSM
        )
        item["blended_trust_score"] = blended
        item["external_prior_pct"] = external_prior_pct
        item["rating_divergence"] = divergence
        item["divergence_alert"] = alert
        item["external_signal"] = ext
        enriched.append(item)
    enriched.sort(key=lambda r: (-r["blended_trust_score"], r["repairer_id"]))
    return enriched
