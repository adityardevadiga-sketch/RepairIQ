"""Live external business & reputation sync using OpenStreetMap (no key needed) and optional Google Places API."""
from datetime import datetime, timezone
import os
from urllib.parse import quote_plus
import httpx
from psycopg2.extras import RealDictCursor
from . import mongo

HEADERS = {
    "User-Agent": "RepairIQ-DBMS-Academic-Project/1.0",
    "Accept": "application/json",
}

# Verified real Bengaluru repair shop node IDs on OpenStreetMap
OSM_NODE_MAP = {
    1: 9465942790,   # iFix India (Koramangala)
    2: 9466182047,   # iConnect Care Technology (Indiranagar)
    3: 7834117238,   # Fixxo (Koramangala)
    4: 6690485197,   # Techmax Solutions (Dell Service Centre) (Jayanagar)
    5: 11006391105,  # F1 Info Solutions & Services (HSR Layout)
    6: 6380374394,   # Gadjoy Repair Services (Whitefield)
    7: 9409250478,   # Smart Mac Care (BTM Layout)
    8: 11178091265,  # Sankalpa Electronics (Malleshwaram)
    9: 4034230238,   # ServiceMyMobile.com (Electronic City / Kudlu Gate)
    10: 12951424132, # Asus Laptop & Mobile Repair (Marathahalli)
}

OVERPASS_ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]


def _fetch_osm_nodes(node_ids: list[int]) -> dict[int, dict]:
    """Fetch real OSM node tags/coordinates via Overpass API, falling back to Nominatim /lookup."""
    if not node_ids:
        return {}
    id_csv = ",".join(str(nid) for nid in node_ids)
    query = f"[out:json][timeout:15];node(id:{id_csv});out body;"
    for url in OVERPASS_ENDPOINTS:
        try:
            r = httpx.post(url, data={"data": query}, headers=HEADERS, timeout=15.0)
            if r.status_code == 200:
                els = r.json().get("elements", [])
                if els:
                    return {int(e["id"]): e for e in els}
        except Exception:
            continue

    # Fallback: OpenStreetMap Nominatim batch lookup
    try:
        osm_ids = ",".join(f"N{nid}" for nid in node_ids)
        r = httpx.get(
            "https://nominatim.openstreetmap.org/lookup",
            params={"osm_ids": osm_ids, "format": "jsonv2", "addressdetails": 1, "extratags": 1},
            headers=HEADERS,
            timeout=15.0,
        )
        if r.status_code == 200:
            out = {}
            for item in r.json():
                nid = int(item["osm_id"])
                tags = {"name": item.get("name"), **(item.get("extratags") or {})}
                addr = item.get("address") or {}
                if addr.get("road"):
                    tags["addr:street"] = addr["road"]
                if addr.get("suburb"):
                    tags["addr:suburb"] = addr["suburb"]
                if addr.get("postcode"):
                    tags["addr:postcode"] = addr["postcode"]
                out[nid] = {
                    "id": nid,
                    "lat": float(item["lat"]),
                    "lon": float(item["lon"]),
                    "tags": tags,
                }
            return out
    except Exception:
        pass
    return {}


def _fetch_google_place(shop_name: str, area: str, api_key: str) -> dict | None:
    """Query Google Places API (New) if GOOGLE_PLACES_API_KEY is configured."""
    if not api_key:
        return None
    try:
        r = httpx.post(
            "https://places.googleapis.com/v1/places:searchText",
            headers={
                "X-Goog-Api-Key": api_key,
                "X-Goog-FieldMask": (
                    "places.id,places.displayName,places.rating,places.userRatingCount,"
                    "places.googleMapsUri,places.formattedAddress,places.businessStatus"
                ),
            },
            json={"textQuery": f"{shop_name} {area} Bengaluru"},
            timeout=10.0,
        )
        if r.status_code == 200:
            places = r.json().get("places") or []
            if places:
                return places[0]
    except Exception:
        pass
    return None


def sync_external_signals(pg_conn) -> dict:
    """Fetch real live OpenStreetMap (+ optional Google Places API) data into MongoDB."""
    with pg_conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """SELECT r.repairer_id, r.shop_name, l.area, l.city
                 FROM repairers r
                 JOIN locations l ON l.location_id = r.location_id
                ORDER BY r.repairer_id"""
        )
        shops = cur.fetchall()

    osm_by_id = _fetch_osm_nodes(list(OSM_NODE_MAP.values()))
    api_key = (os.getenv("GOOGLE_PLACES_API_KEY") or "").strip()
    now = datetime.now(timezone.utc)
    mdb = mongo.get_mongo_db()
    mongo.ensure_indexes(mdb)

    osm_ok = 0
    google_ok = 0
    for s in shops:
        rid = int(s["repairer_id"])
        shop_name = s["shop_name"]
        area = s["area"]
        nid = OSM_NODE_MAP.get(rid)
        el = osm_by_id.get(nid) if nid else None
        tags = (el or {}).get("tags") or {}

        osm_verified = bool(el)
        if osm_verified:
            osm_ok += 1

        addr_parts = [
            tags.get("addr:housenumber"),
            tags.get("addr:street"),
            tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
            tags.get("addr:postcode"),
        ]
        osm_address = ", ".join(p for p in addr_parts if p) or None
        osm_url = f"https://www.openstreetmap.org/node/{nid}" if nid else None
        maps_query = quote_plus(f"{shop_name} {area} {s['city']}")
        default_gmaps = f"https://www.google.com/maps/search/?api=1&query={maps_query}"

        place = _fetch_google_place(shop_name, area, api_key) if api_key else None
        if place and place.get("rating") is not None:
            google_ok += 1
            g_rating = float(place["rating"])
            g_count = int(place.get("userRatingCount") or 0)
            g_status = place.get("businessStatus")
            g_url = place.get("googleMapsUri") or default_gmaps
            g_source = "google_places_api_live"
            data_source = "openstreetmap_live+google_places_live"
        else:
            g_rating = None
            g_count = None
            g_status = None
            g_url = default_gmaps
            g_source = "google_places_api_error" if api_key else "api_key_not_configured"
            data_source = "openstreetmap_live" if osm_verified else "unverified"

        doc = {
            "repairer_id": rid,
            "shop_name": shop_name,
            "osm_verified": osm_verified,
            "osm_node_id": nid,
            "osm_name": tags.get("name"),
            "osm_category": tags.get("craft") or tags.get("shop"),
            "osm_address": osm_address,
            "osm_phone": tags.get("phone") or tags.get("contact:phone"),
            "osm_website": tags.get("website") or tags.get("contact:website"),
            "latitude": el.get("lat") if el else None,
            "longitude": el.get("lon") if el else None,
            "osm_url": osm_url,
            "google_maps_url": g_url,
            "google_rating": g_rating,
            "google_review_count": g_count,
            "google_business_status": g_status,
            "google_source": g_source,
            "data_source": data_source,
            "synced_at": now,
        }
        mdb.repairer_external_signals.update_one(
            {"repairer_id": rid},
            {"$set": doc},
            upsert=True,
        )

    return {
        "synced": len(shops),
        "osm_verified": osm_ok,
        "google_live": google_ok,
        "google_api_configured": bool(api_key),
        "synced_at": now.isoformat().replace("+00:00", "Z"),
    }
