"""Seed MongoDB (repairiq) from the live PostgreSQL database.

Creates indexes and idempotently populates:
  1. device_specs      — category-specific hardware specs for every device_model in PostgreSQL
  2. repair_notes      — realistic technician symptoms, diagnostic steps, tips & tags for completed repairs
  3. repair_event_log  — chronological lifecycle timelines for existing repair requests

Run from the project root:
    python db/seed_mongo.py
"""
from datetime import datetime, time, timedelta, timezone
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from app import external_sync, mongo

load_dotenv()

# Category-specific semi-structured specs keyed by (brand, model_name)
DEVICE_SPECS_CATALOG = {
    ('OnePlus', '11R 5G'): {
        "specs": {'display': '6.74-inch AMOLED, 120Hz',
                  'battery_mah': 5000,
                  'charging_port': 'USB-C, 100W SUPERVOOC',
                  'common_spares': ['AMOLED Screen', 'Dual-Cell Battery', 'Charging Board']},
        "repairability_notes": 'Glass back lifts with even heat; disconnect the dual-cell battery before touching the charging board.',
    },
    ('Google', 'Pixel 7a'): {
        "specs": {'display': '6.1-inch OLED, 90Hz',
                  'battery_mah': 4385,
                  'charging_port': 'USB-C 3.2',
                  'ingress_protection': 'IP67',
                  'common_spares': ['OLED Display Kit', 'Battery', 'Camera Bar Glass']},
        "repairability_notes": 'Opens from the display side; recalibrate the under-display fingerprint reader after a screen swap.',
    },
    ('Apple', 'iPhone 14'): {
        "specs": {'display': '6.1-inch Super Retina XDR OLED, 60Hz',
                  'battery_mah': 3279,
                  'charging_port': 'Lightning flex assembly',
                  'ingress_protection': 'IP68',
                  'common_spares': ['OLED Display', 'Battery', 'Lightning Dock Flex']},
        "repairability_notes": 'Back glass comes off separately, which makes battery access easier than on the iPhone 13.',
    },
    ('Apple', 'MacBook Air M2'): {
        "specs": {'display': '13.6-inch Liquid Retina, 2560x1664',
                  'battery_wh': 52.6,
                  'ram_slots': 'Unified memory (not upgradable)',
                  'storage_bays': 'Soldered SSD',
                  'charging_port': 'MagSafe 3 + 2x Thunderbolt / USB 4',
                  'cooling': 'Fanless'},
        "repairability_notes": 'Pentalobe bottom screws; the battery uses stretch-release adhesive tabs.',
    },
    ('Dell', 'XPS 13 9315'): {
        "specs": {'display': '13.4-inch FHD+, 1920x1200',
                  'battery_wh': 51,
                  'ram_slots': 'Soldered LPDDR5',
                  'storage_bays': 'Soldered SSD',
                  'charging_port': '2x Thunderbolt 4 (USB-C)',
                  'cooling': 'Fan with heat pipe'},
        "repairability_notes": 'Memory and storage are soldered, so back up data before any board work.',
    },
    ('Lenovo', 'ThinkPad X1 C10'): {
        "specs": {'display': '14-inch WUXGA IPS, 1920x1200',
                  'battery_wh': 57,
                  'ram_slots': 'Soldered LPDDR5',
                  'storage_bays': '1x M.2 2280 NVMe',
                  'charging_port': '2x Thunderbolt 4 (USB-C)',
                  'cooling': 'Dual fans'},
        "repairability_notes": 'Captive bottom screws and a modular SSD; disable the battery in BIOS before servicing.',
    },
    ('HP', 'Pavilion 15'): {
        "specs": {'display': '15.6-inch FHD IPS',
                  'battery_wh': 41,
                  'ram_slots': '2x SO-DIMM (upgradable)',
                  'storage_bays': '1x M.2 NVMe',
                  'charging_port': 'DC barrel jack + USB-C',
                  'cooling': 'Fan with heat pipe'},
        "repairability_notes": 'Some bottom screws sit under the rubber feet; the DC jack cable is modular.',
    },
    ('ASUS', 'ROG Zephyrus G14'): {
        "specs": {'display': '14-inch QHD+, 165Hz',
                  'battery_wh': 76,
                  'ram_slots': 'Soldered + 1x SO-DIMM (DDR5)',
                  'storage_bays': '1x M.2 2280 NVMe',
                  'charging_port': 'DC jack + USB-C PD',
                  'cooling': 'Dual fans, liquid metal on CPU'},
        "repairability_notes": 'Liquid metal is conductive: mask the area around the CPU before removing the heatsink.',
    },
    ('Acer', 'Swift Go 14'): {
        "specs": {'display': '14-inch 2.8K OLED, 90Hz',
                  'battery_wh': 65,
                  'ram_slots': 'Soldered LPDDR5',
                  'storage_bays': '1x M.2 NVMe',
                  'charging_port': '2x Thunderbolt 4 (USB-C)',
                  'cooling': 'Dual fans'},
        "repairability_notes": 'The OLED panel is thin; support the whole lid when separating it.',
    },
    ("Samsung", "Galaxy S23"): {
        "specs": {
            "display": "6.1-inch Dynamic AMOLED 2X, 120Hz",
            "battery_mah": 3900,
            "charging_port": "USB-C 3.2 (modular daughterboard)",
            "ingress_protection": "IP68 (requires new adhesive gasket)",
            "common_spares": ["OLED Assembly", "USB-C Sub-board", "Battery Pull-Tab Kit"],
        },
        "repairability_notes": "Back glass opens with 80C heat; battery uses pull tabs; modular charging sub-board.",
    },
    ("Apple", "iPhone 13"): {
        "specs": {
            "display": "6.1-inch Super Retina XDR OLED",
            "battery_mah": 3227,
            "charging_port": "Lightning flex assembly",
            "ingress_protection": "IP68 (perimeter adhesive seal)",
            "common_spares": ["OLED Display", "Battery Pack", "Lightning Flex", "Earpiece Sensor Flex"],
        },
        "repairability_notes": "Pentalobe screws at bottom; transfer Face ID/ambient sensor carefully during display swap.",
    },
    ("OnePlus", "Nord CE 3"): {
        "specs": {
            "display": "6.7-inch Fluid AMOLED, 120Hz",
            "battery_mah": 5000,
            "charging_port": "USB-C 80W SuperVOOC sub-board",
            "ingress_protection": "Splash resistant (rubber gaskets)",
            "common_spares": ["AMOLED Panel", "5000mAh Dual-Cell Battery", "USB-C Board"],
        },
        "repairability_notes": "Plastic back cover removes cleanly with mild heat; dual-cell battery requires ESD-safe lift.",
    },
    ("Xiaomi", "Redmi Note 12"): {
        "specs": {
            "display": "6.67-inch AMOLED, 120Hz",
            "battery_mah": 5000,
            "charging_port": "USB-C 33W daughterboard",
            "ingress_protection": "IP53 dust/splash resistant",
            "common_spares": ["AMOLED Screen", "BN5M Battery", "Charging Sub-board", "Side Fingerprint Flex"],
        },
        "repairability_notes": "Straightforward Phillips screws; keep side-mounted fingerprint flex clear while prying midframe.",
    },
    ("Realme", "11 Pro"): {
        "specs": {
            "display": "6.7-inch Curved AMOLED, 120Hz",
            "battery_mah": 5000,
            "charging_port": "USB-C 67W SuperVOOC board",
            "ingress_protection": "Basic splash seals",
            "common_spares": ["Curved AMOLED Assembly", "Battery", "Main Camera Module"],
        },
        "repairability_notes": "Curved glass edges require even heat distribution; verify display flex seating before closing.",
    },
    ("Google", "Pixel 7"): {
        "specs": {
            "display": "6.3-inch OLED, 90Hz",
            "battery_mah": 4355,
            "charging_port": "USB-C (soldered to mainboard)",
            "ingress_protection": "IP68",
            "common_spares": ["OLED Display with Fingerprint Sensor", "Battery", "Camera Bar Glass"],
        },
        "repairability_notes": "Front-entry display design; USB-C port requires micro-soldering if damaged; recalibrate optical fingerprint.",
    },
    ("Vivo", "T3X"): {
        "specs": {
            "display": "6.72-inch IPS LCD, 120Hz",
            "battery_mah": 6000,
            "charging_port": "USB-C 44W sub-board",
            "ingress_protection": "IP64",
            "common_spares": ["LCD Assembly", "6000mAh Battery", "USB-C Sub-board"],
        },
        "repairability_notes": "High-capacity 6000mAh cell; modular bottom daughterboard simplifies charging and mic repairs.",
    },
    ("Dell", "Inspiron 15"): {
        "specs": {
            "display": "15.6-inch FHD IPS Anti-Glare",
            "battery_wh": 41,
            "ram_slots": "2x DDR4 SO-DIMM (upgradable)",
            "storage_bays": "1x M.2 NVMe SSD + 2.5-inch SATA bay",
            "charging_port": "DC barrel jack cable (modular)",
            "cooling": "Single heat-pipe + replaceable fan",
        },
        "repairability_notes": "Bottom cover comes off with 9 Phillips screws; battery, RAM, SSD, and DC jack are all modular.",
    },
    ("HP", "Pavilion 14"): {
        "specs": {
            "display": "14-inch FHD IPS Micro-Edge",
            "battery_wh": 43,
            "ram_slots": "2x DDR4 SO-DIMM",
            "storage_bays": "1x M.2 NVMe PCIe",
            "charging_port": "Blue-tip DC jack + USB-C PD",
            "cooling": "Single blower fan with copper heatpipe",
        },
        "repairability_notes": "Hidden screws under rubber feet strips; clean fan fins and repaste CPU during thermal servicing.",
    },
    ("Lenovo", "IdeaPad Slim 3"): {
        "specs": {
            "display": "15.6-inch FHD TN/IPS",
            "battery_wh": 45,
            "ram_slots": "Soldered + 1x SO-DIMM slot",
            "storage_bays": "1x M.2 2242/2280 NVMe",
            "charging_port": "Round DC jack / USB-C PD",
            "cooling": "Single fan assembly",
        },
        "repairability_notes": "Easy bottom-case access; check hinge brass inserts for cracks when servicing display lid.",
    },
    ("Apple", "MacBook Air M1"): {
        "specs": {
            "display": "13.3-inch Retina IPS (2560x1600)",
            "battery_wh": 49.9,
            "ram_slots": "Unified SoC memory (non-upgradable)",
            "storage_bays": "Soldered NAND",
            "charging_port": "2x Thunderbolt / USB 4 (modular I/O board)",
            "cooling": "Fanless aluminum heat spreader",
        },
        "repairability_notes": "P5 Pentalobe bottom screws; battery uses stretch-release adhesive tabs; modular USB-C I/O board.",
    },
    ("Asus", "VivoBook 15"): {
        "specs": {
            "display": "15.6-inch FHD OLED/IPS",
            "battery_wh": 42,
            "ram_slots": "Onboard + 1x SO-DIMM",
            "storage_bays": "1x M.2 NVMe SSD",
            "charging_port": "DC barrel jack (soldered on board)",
            "cooling": "IceBlade single fan + heatpipe",
        },
        "repairability_notes": "Watch screw lengths around bottom cover; keyboard replacement requires palmrest disassembly.",
    },
    ("Acer", "Aspire 5"): {
        "specs": {
            "display": "15.6-inch FHD IPS",
            "battery_wh": 48,
            "ram_slots": "Onboard + 1x DDR4 SO-DIMM",
            "storage_bays": "1x M.2 NVMe + 2.5-inch SATA kit",
            "charging_port": "Modular DC-in harness",
            "cooling": "Dual-pipe single fan",
        },
        "repairability_notes": "Standard Phillips fasteners throughout; modular DC jack, battery, and cooling fan are quick swaps.",
    },
}

# Fault-category templates for realistic technician repair_notes
FAULT_NOTE_TEMPLATES = {
    "Battery": {
        "symptoms": ["rapid battery drain below 30%", "device shuts down unexpectedly under load"],
        "diagnostic_steps": [
            "Measured battery cycle count and cell internal resistance",
            "Verified standby current draw on DC bench supply (normal idle)",
            "Replaced battery pack and calibrated 0-100% charge cycle",
        ],
        "technician_tips": "Avoid bending lithium pouch during removal; verify adhesive pull tabs and connector latch.",
        "tags": ["battery_replacement", "power_calibration", "cell_degradation"],
    },
    "Charging": {
        "symptoms": ["intermittent charging when cable moved", "no fast-charge negotiation"],
        "diagnostic_steps": [
            "Inspected charging port pins under microscope for lint or oxidation",
            "Measured VBUS 5V/9V rail and charging IC current draw with USB meter",
            "Replaced charging sub-board / DC jack and verified sustained fast charging",
        ],
        "technician_tips": "Test with both standard 5V and PD/fast-charge adapters before sealing device.",
        "tags": ["charging_port", "vbus_check", "usb_subboard"],
    },
    "Display": {
        "symptoms": ["cracked outer glass or flickering lines", "partial touch unresponsiveness"],
        "diagnostic_steps": [
            "Inspected display flex connector and socket under magnification",
            "Verified display power rails (1.8V / 3.3V) on logic board",
            "Dry-tested replacement display assembly before applying frame adhesive",
        ],
        "technician_tips": "Clean old frame adhesive thoroughly and test brightness, touch grid, and proximity sensor before sealing.",
        "tags": ["display_replacement", "flex_inspection", "frame_reseal"],
    },
    "Camera": {
        "symptoms": ["camera app freezes or blurry autofocus", "black viewfinder on primary lens"],
        "diagnostic_steps": [
            "Tested camera module in hardware diagnostics mode",
            "Reseated camera FPC connector and inspected lens OIS actuator",
            "Replaced camera module and verified focus, flash, and stabilization",
        ],
        "technician_tips": "Keep dust off exposed sensor glass; always wear finger cots when handling camera modules.",
        "tags": ["camera_module", "ois_focus_test", "fpc_reseat"],
    },
    "Speaker": {
        "symptoms": ["distorted crackling audio at high volume", "no sound from bottom speaker"],
        "diagnostic_steps": [
            "Cleared metallic dust from speaker mesh and checked contact pads",
            "Measured speaker coil impedance (expected 6-8 ohms)",
            "Replaced speaker assembly and verified stereo balance",
        ],
        "technician_tips": "Verify acoustic gasket alignment so sound does not leak internally into the microphone.",
        "tags": ["speaker_assembly", "audio_impedance", "mesh_clean"],
    },
    "Microphone": {
        "symptoms": ["callers cannot hear voice", "very faint voice recording"],
        "diagnostic_steps": [
            "Tested primary and secondary noise-cancellation mics separately",
            "Checked microphone aperture for debris blockage",
            "Replaced bottom mic sub-board and verified clear voice capture",
        ],
        "technician_tips": "Never poke sharp tools into mic port; replace rubber acoustic boot cleanly.",
        "tags": ["mic_subboard", "audio_path_test", "aperture_clear"],
    },
    "Buttons": {
        "symptoms": ["unresponsive power/volume switch or dead keys", "button stuck pressed"],
        "diagnostic_steps": [
            "Tested tactile dome continuity with multimeter",
            "Inspected button/keyboard ribbon cable for tears or oxidation",
            "Replaced switch flex / keyboard assembly and verified every key actuation",
        ],
        "technician_tips": "Confirm clean tactile click after reassembly so the frame does not pinch the switch.",
        "tags": ["switch_flex", "continuity_test", "keyboard_assembly"],
    },
    "Motherboard": {
        "symptoms": ["no power / dead board", "thermal throttling and sudden shutdowns"],
        "diagnostic_steps": [
            "Checked main power rails for short to ground using thermal camera and multimeter",
            "Cleaned corrosion / replaced shorted SMD capacitor or re-applied thermal paste",
            "Ran 30-minute stress and thermal stability test",
        ],
        "technician_tips": "Always isolate shorted rails before injecting current; document board revision and thermal deltas.",
        "tags": ["board_level_repair", "short_detection", "thermal_rework"],
    },
    "Software": {
        "symptoms": ["stuck on boot logo / boot loop", "severe OS lag and app crashes"],
        "diagnostic_steps": [
            "Checked storage health (SMART / eMMC wear) and backed up accessible user data",
            "Reflashed verified stock firmware / performed clean OS recovery",
            "Verified Wi-Fi, baseband/drivers, and boot stability across restarts",
        ],
        "technician_tips": "Confirm storage health before reflashing so failing NAND does not cause repeat boot loops.",
        "tags": ["firmware_reflash", "os_recovery", "storage_health_check"],
    },
}


IST = timezone(timedelta(hours=5, minutes=30))


def _dt(d, hour=10):
    if d is None:
        return datetime.now(timezone.utc)
    return datetime.combine(d, time(hour, 0, 0), tzinfo=IST)


def seed():
    dsn = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/repairiq")
    pg = psycopg2.connect(dsn)
    mdb = mongo.get_mongo_db()
    mongo.ensure_indexes(mdb)

    with pg.cursor(cursor_factory=RealDictCursor) as cur:
        # 1. Seed device_specs for every device_model in PostgreSQL
        cur.execute("SELECT device_model_id, category, brand, model_name, release_year FROM device_models ORDER BY device_model_id")
        models = cur.fetchall()
        for m in models:
            tpl = DEVICE_SPECS_CATALOG.get((m["brand"], m["model_name"])) or {
                "specs": {
                    "category": m["category"],
                    "release_year": m["release_year"],
                    "modular_serviceability": "Standard commercial assembly",
                },
                "repairability_notes": "Standard disassembly; follow ESD precautions.",
            }
            mdb.device_specs.update_one(
                {"device_model_id": m["device_model_id"]},
                {
                    "$set": {
                        "category": m["category"],
                        "brand": m["brand"],
                        "model_name": m["model_name"],
                        "release_year": m["release_year"],
                        "specs": tpl["specs"],
                        "repairability_notes": tpl["repairability_notes"],
                    }
                },
                upsert=True,
            )

        # 2. Seed repair_notes for all repairs in PostgreSQL (idempotent by repair_id)
        cur.execute("""
            SELECT r.repair_id, r.status, r.completion_date, r.start_date, r.repair_result,
                   dg.diagnosed_fault_id AS fault_id, dg.findings,
                   ft.fault_category, ft.fault_name,
                   rq.device_model_id, rq.selected_repairer_id AS repairer_id
              FROM repairs r
              JOIN diagnoses dg ON dg.diagnosis_id = r.diagnosis_id
              JOIN faults ft ON ft.fault_id = dg.diagnosed_fault_id
              JOIN repair_requests rq ON rq.request_id = dg.request_id
             ORDER BY r.repair_id
        """)
        repairs = cur.fetchall()
        for r in repairs:
            tpl = FAULT_NOTE_TEMPLATES.get(r["fault_category"], FAULT_NOTE_TEMPLATES["Software"])
            fault_tag = r["fault_name"].lower().replace("/", "").replace(" ", "_")
            tags = list(dict.fromkeys([fault_tag] + tpl["tags"]))
            symptoms = list(tpl["symptoms"])
            if r["findings"]:
                symptoms = [r["findings"]] + symptoms[:1]
            mdb.repair_notes.update_one(
                {"repair_id": r["repair_id"]},
                {
                    "$set": {
                        "device_model_id": r["device_model_id"],
                        "fault_id": r["fault_id"],
                        "repairer_id": r["repairer_id"],
                        "symptoms": symptoms,
                        "diagnostic_steps": tpl["diagnostic_steps"],
                        "technician_tips": tpl["technician_tips"],
                        "tags": tags,
                        "updated_at": _dt(r["completion_date"] or r["start_date"], 17),
                    },
                    "$setOnInsert": {"recorded_at": _dt(r["completion_date"] or r["start_date"], 17)},
                },
                upsert=True,
            )

        # 3. Seed repair_event_log for all requests in PostgreSQL (idempotent by request_id)
        cur.execute("""
            SELECT rq.request_id, rq.customer_id, rq.selected_repairer_id, rq.request_date, rq.status,
                   dg.diagnosis_id, dg.diagnosis_date, dg.estimated_cost, dg.customer_decision,
                   r.repair_id, r.start_date, r.completion_date, r.repair_result, r.total_cost
              FROM repair_requests rq
              LEFT JOIN LATERAL (
                  SELECT diagnosis_id, diagnosis_date, estimated_cost, customer_decision
                    FROM diagnoses WHERE request_id = rq.request_id ORDER BY diagnosis_id DESC LIMIT 1
              ) dg ON TRUE
              LEFT JOIN repairs r ON r.diagnosis_id = dg.diagnosis_id
             ORDER BY rq.request_id
        """)
        reqs = cur.fetchall()
        for rq in reqs:
            events = [{"stage": "Submitted", "actor": f"customer:{rq['customer_id']}", "at": _dt(rq["request_date"], 9)}]
            if rq["selected_repairer_id"]:
                events.append({
                    "stage": "Repairer Selected",
                    "actor": f"customer:{rq['customer_id']}",
                    "at": _dt(rq["request_date"], 10),
                    "repairer_id": rq["selected_repairer_id"],
                })
            if rq["diagnosis_id"]:
                events.append({
                    "stage": "Diagnosed",
                    "actor": f"repairer:{rq['selected_repairer_id']}",
                    "at": _dt(rq["diagnosis_date"], 13),
                    "estimated_cost": float(rq["estimated_cost"]),
                })
                if rq["customer_decision"] in ("Approved", "Rejected"):
                    events.append({
                        "stage": rq["customer_decision"],
                        "actor": f"customer:{rq['customer_id']}",
                        "at": _dt(rq["diagnosis_date"], 15),
                    })
            if rq["repair_id"]:
                events.append({
                    "stage": "Repair Started",
                    "actor": f"repairer:{rq['selected_repairer_id']}",
                    "at": _dt(rq["start_date"], 11),
                    "repair_id": rq["repair_id"],
                })
                if rq["completion_date"]:
                    events.append({
                        "stage": "Completed",
                        "actor": f"repairer:{rq['selected_repairer_id']}",
                        "at": _dt(rq["completion_date"], 17),
                        "repair_result": rq["repair_result"],
                        "total_cost": float(rq["total_cost"]),
                    })
            doc = {"events": events, "created_at": _dt(rq["request_date"], 9)}
            if rq["repair_id"]:
                doc["repair_id"] = rq["repair_id"]
            mdb.repair_event_log.update_one(
                {"request_id": rq["request_id"]},
                {"$set": doc},
                upsert=True,
            )

        # 4. Sync real OpenStreetMap (+ optional Google Places API) external signals live
        sync_summary = external_sync.sync_external_signals(pg)
        print("Live external signal sync:", sync_summary)

    pg.close()
    print("MongoDB seed complete:", mongo.mongo_status())


if __name__ == "__main__":
    seed()
