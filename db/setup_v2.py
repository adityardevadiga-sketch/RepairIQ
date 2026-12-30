"""One-time setup of the new database `repairiq_v2`. Your old database is only read, never changed.

    python db/setup_v2.py --old-env D:\\RepairIQ\\.env

Creates and fills PostgreSQL + MongoDB `repairiq_v2`, copies accounts you added yourself (such as an 11th shop,
with its stock and password) from the old database, and writes a new .env with a fresh JWT secret.
"""
import argparse
import os
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEW = "repairiq_v2"

ap = argparse.ArgumentParser()
ap.add_argument("--old-env", default=str(ROOT.parent / "RepairIQ" / ".env"))
args = ap.parse_args()

import psycopg2  # noqa: E402
from dotenv import dotenv_values  # noqa: E402

env_path = Path(args.old_env)
if not env_path.exists():
    sys.exit(f"Could not find {env_path}. Pass the right path with --old-env")
old = dotenv_values(env_path, encoding="utf-8-sig")
old_dsn = old["DATABASE_URL"]
new_dsn = re.sub(r"/[^/?]+(\?.*)?$", lambda m: f"/{NEW}{m.group(1) or ''}", old_dsn)
mongo_url = old.get("MONGO_URL") or "mongodb://127.0.0.1:27017"
if old_dsn == new_dsn:
    sys.exit(f"{env_path} already points to {NEW}. Pass the .env of the old project.")

os.environ.update(DATABASE_URL=new_dsn, MONGO_URL=mongo_url, MONGO_DB=NEW)
if old.get("GOOGLE_PLACES_API_KEY"):
    os.environ["GOOGLE_PLACES_API_KEY"] = old["GOOGLE_PLACES_API_KEY"]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "db"))
from app import mongo  # noqa: E402

if mongo.mongo_status()["status"] != "ok":
    sys.exit("MongoDB is not running. Start it first (db\\start_mongo.bat), then run this again.")

src = psycopg2.connect(old_dsn)
src.set_session(readonly=True, autocommit=True)
with src.cursor() as cur:
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (NEW,))
    if cur.fetchone():
        sys.exit(f"The database {NEW} already exists, so nothing was done.")

admin = psycopg2.connect(old_dsn)
admin.autocommit = True
with admin.cursor() as cur:
    cur.execute(f'CREATE DATABASE "{NEW}"')
admin.close()
print(f"Created PostgreSQL database {NEW}")

try:
    dst = psycopg2.connect(new_dsn)
    dst.autocommit = True                      # seed.sql has its own BEGIN / COMMIT
    with dst.cursor() as cur:
        for name in ("schema.sql", "seed.sql"):
            cur.execute((ROOT / "db" / name).read_text(encoding="utf-8"))
            print(f"Loaded {name}")
    dst.autocommit = False

    with src.cursor() as s, dst.cursor() as d:
        d.execute("SELECT area, location_id FROM locations")
        area_id = dict(d.fetchall())
        s.execute("SELECT location_id, area FROM locations")
        loc = {i: area_id.get(a, 1) for i, a in s.fetchall()}
        for table, key, cols in (
            ("customers", "customer_id", "name, phone, email, password_hash, location_id, registered_on"),
            ("repairers", "repairer_id", "shop_name, technician_name, phone, email, password_hash, location_id, registered_on, specialization, experience_years"),
        ):
            names = cols.split(", ")
            d.execute(f"SELECT {key}, email FROM {table}")
            have = d.fetchall()
            used, emails = {r[0] for r in have}, {r[1] for r in have}
            s.execute(f"SELECT {key}, {cols} FROM {table} ORDER BY {key}")
            for old_id, *row in s.fetchall():
                rec = dict(zip(names, row))
                if rec["email"] in emails or rec["email"].startswith("apitest-"):
                    continue
                rec["location_id"] = loc[rec["location_id"]]
                new_id = old_id if old_id not in used else max(used) + 1
                used.add(new_id)
                d.execute(f"INSERT INTO {table} ({key}, {cols}) VALUES ({', '.join(['%s'] * (len(names) + 1))})",
                          [new_id] + [rec[n] for n in names])
                print(f"Copied {table[:-1]}: {rec.get('shop_name') or rec['name']} (id {new_id})")
                if table == "repairers":
                    s.execute("SELECT i.quantity, p.part_name FROM inventory i JOIN parts p USING (part_id) WHERE repairer_id = %s", (old_id,))
                    for qty, part in s.fetchall():
                        d.execute("INSERT INTO inventory (repairer_id, part_id, quantity) SELECT %s, part_id, %s FROM parts WHERE part_name = %s",
                                  (new_id, qty, part))
            d.execute(f"SELECT setval(pg_get_serial_sequence('{table}', '{key}'), (SELECT max({key}) FROM {table}))")
    dst.commit()
    dst.close()
except Exception:
    print(f"\nSetup failed. The old database is unchanged. Delete the unfinished database {NEW} in pgAdmin before trying again.")
    raise

lines = ["# Written by db/setup_v2.py", f"DATABASE_URL={new_dsn}", f"MONGO_URL={mongo_url}", f"MONGO_DB={NEW}", f"JWT_SECRET={secrets.token_urlsafe(48)}"]
if old.get("GOOGLE_PLACES_API_KEY"):
    lines.append(f"GOOGLE_PLACES_API_KEY={old['GOOGLE_PLACES_API_KEY']}")
(ROOT / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Wrote .env")

import seed_mongo  # noqa: E402

seed_mongo.seed()
print("\nSetup finished.")
