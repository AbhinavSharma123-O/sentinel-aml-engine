import csv, json, random, uuid, os
from datetime import datetime, timedelta

# Find exactly where this script lives
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Look for the CSVs in the exact same folder as the script
EDGES_FILE    = os.path.join(SCRIPT_DIR, "er_intelligence_edges.csv")
ENTITIES_FILE = os.path.join(SCRIPT_DIR, "resolved_entities.csv")
OUTPUT_FILE   = os.path.join(SCRIPT_DIR, "transactions.csv")

# ── Load entities ───────────────────────────────────────────────────────────

# ── Load entities ───────────────────────────────────────────────────────────
entities  = {}
companies = []
individuals = []

with open(ENTITIES_FILE) as f:
    for row in csv.DictReader(f):
        entities[row["raw_id"]] = row
        if row["type"] == "COMPANY":    companies.append(row["raw_id"])
        if row["type"] == "INDIVIDUAL": individuals.append(row["raw_id"])

# ── Load suspicious pairs from ER edges ─────────────────────────────────────
suspicious_pairs = []
with open(EDGES_FILE) as f:
    for row in csv.DictReader(f):
        exp = {}
        try: exp = json.loads(row["explainability"])
        except: pass
        if row["edge_type"] in ("SHARED_PII_NETWORK",) and exp.get("opsec_failure"):
            suspicious_pairs.append({
                "sender_raw_id":   row["source_id"],
                "receiver_raw_id": row["target_id"],
                "confidence":      float(row["confidence_score"])
            })

print(f"Loaded: {len(entities)} entities | {len(suspicious_pairs)} suspicious pairs")

# ── Transaction generation settings ─────────────────────────────────────────
START_TIME      = datetime.now() - timedelta(hours=6)
TOTAL_TXN       = 600
AML_RATIO       = 0.15          # 15% are suspicious
CHANNELS        = ["SWIFT","ACH","CRYPTO","CARD","WIRE","SEPA"]

NORMAL_AMOUNT   = (10, 1500)
AML_PATTERNS    = [
    # Structuring: sub-threshold
    {"name": "structuring", "amount_range": (8500, 9999),   "burst": True},
    # Large placement
    {"name": "placement",   "amount_range": (75000, 250000), "burst": False},
    # Round-trip layering
    {"name": "layering",    "amount_range": (20000, 80000),  "burst": True},
]

rows = []
current_time = START_TIME

for i in range(TOTAL_TXN):
    is_aml = random.random() < AML_RATIO and suspicious_pairs

    if is_aml:
        pair    = random.choice(suspicious_pairs)
        pattern = random.choice(AML_PATTERNS)
        amount  = round(random.uniform(*pattern["amount_range"]), 2)

        # For burst patterns, cluster timestamps
        if pattern["burst"]:
            current_time += timedelta(seconds=random.uniform(0.5, 3))
        else:
            current_time += timedelta(seconds=random.uniform(5, 20))

        row = {
            "txn_id":          f"TXN_{str(uuid.uuid4())[:8].upper()}",
            "sender_raw_id":   pair["sender_raw_id"],
            "receiver_raw_id": pair["receiver_raw_id"],
            "amount":          amount,
            "channel":         random.choice(CHANNELS),
            "timestamp":       current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "is_aml_pattern":  True,
            "pattern_type":    pattern["name"],
            "confidence":      pair["confidence"]
        }
    else:
        # Normal transaction between random entities
        all_ids = list(entities.keys())
        sender   = random.choice(all_ids)
        receiver = random.choice(all_ids)
        while receiver == sender:
            receiver = random.choice(all_ids)

        amount       = round(random.uniform(*NORMAL_AMOUNT), 2)
        current_time += timedelta(seconds=random.uniform(1, 8))

        row = {
            "txn_id":          f"TXN_{str(uuid.uuid4())[:8].upper()}",
            "sender_raw_id":   sender,
            "receiver_raw_id": receiver,
            "amount":          amount,
            "channel":         random.choice(CHANNELS),
            "timestamp":       current_time.strftime("%Y-%m-%d %H:%M:%S"),
            "is_aml_pattern":  False,
            "pattern_type":    "normal",
            "confidence":      0.0
        }

    rows.append(row)

# Sort by timestamp
rows.sort(key=lambda r: r["timestamp"])

# Write CSV
fieldnames = ["txn_id","sender_raw_id","receiver_raw_id","amount","channel",
              "timestamp","is_aml_pattern","pattern_type","confidence"]

with open(OUTPUT_FILE, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

aml_count  = sum(1 for r in rows if r["is_aml_pattern"])
norm_count = len(rows) - aml_count

print(f"\n✅ Generated {len(rows)} transactions → {OUTPUT_FILE}")
print(f"   AML pattern: {aml_count} ({aml_count/len(rows)*100:.1f}%)")
print(f"   Normal:      {norm_count} ({norm_count/len(rows)*100:.1f}%)")
print(f"   Time window: {rows[0]['timestamp']} → {rows[-1]['timestamp']}")
print(f"\nNext step: python stream_simulator.py")
