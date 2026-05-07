import os
import pandas as pd
import random
import uuid
import numpy as np
from datetime import datetime, timedelta
from faker import Faker

fake = Faker()

# ==========================================
# 1. MESSY DATA HELPERS
# ==========================================
def generate_aliases(full_name):
    """Creates adversarial variations of a name."""
    parts = full_name.split()
    if len(parts) < 2: return [full_name]
    
    first, last = parts[0], parts[-1]
    aliases = [
        full_name,                                  # Perfect
        f"{first[0]}. {last}",                      # Initial (V. Dragov)
        f"{first.lower()} {last.lower()}",          # Lowercase
        f"{last}, {first}",                         # Reversed
    ]
    
    # Introduce a typo (swap two characters)
    if len(first) > 3:
        typo_first = first[:-2] + first[-1] + first[-2]
        aliases.append(f"{typo_first} {last}")
        
    return random.sample(aliases, k=random.randint(1, 3)) # Return 1 to 3 messy versions

# ==========================================
# 2. GENERATE ENTITIES & IDENTIFIERS
# ==========================================
def generate_adversarial_data(num_base_individuals=150, num_companies=40):
    entities = []
    identifiers = []
    identity_links = []
    
    # --- A. Normal Individuals (With messy aliases) ---
    for _ in range(num_base_individuals):
        canonical_id = f"CANON_{uuid.uuid4().hex[:8]}"
        base_name = fake.name()
        phone = fake.phone_number()
        device_id = f"DEV_{uuid.uuid4().hex[:6]}"
        
        for alias in generate_aliases(base_name):
            raw_id = f"RAW_{uuid.uuid4().hex[:8]}"
            entities.append({
                "raw_id": raw_id, "canonical_id": canonical_id, 
                "name": alias, "type": "INDIVIDUAL", "country": fake.country_code()
            })
            # Link to PII
            identity_links.append({"from_entity": raw_id, "to_identifier": phone, "rel_type": "HAS_PHONE"})
            identity_links.append({"from_entity": raw_id, "to_identifier": device_id, "rel_type": "LOGGED_IN_FROM"})
            
        identifiers.extend([
            {"id": phone, "type": "PHONE"},
            {"id": device_id, "type": "DEVICE"}
        ])

    # --- B. Normal Companies ---
    for _ in range(num_companies):
        raw_id = f"COMP_{uuid.uuid4().hex[:8]}"
        entities.append({
            "raw_id": raw_id, "canonical_id": raw_id, 
            "name": fake.company(), "type": "COMPANY", "country": fake.country_code()
        })

    # --- C. THE ADVERSARIAL INJECTION (Mastermind & Decoys) ---
    mastermind_canon = "CANON_MASTER"
    mastermind_device = "DEV_BURNER_007" # The OPSEC failure
    
    # Mastermind Aliases
    for name in ["Victor Dragov", "V. Dragov", "Viktor Dragov"]:
        raw_id = f"RAW_{uuid.uuid4().hex[:8]}"
        entities.append({"raw_id": raw_id, "canonical_id": mastermind_canon, "name": name, "type": "INDIVIDUAL", "country": "RU"})
        identity_links.append({"from_entity": raw_id, "to_identifier": mastermind_device, "rel_type": "LOGGED_IN_FROM"})

    # The Straw Men (Decoys who look legally clean but use the mastermind's laptop)
    decoy_a_raw = "RAW_DECOY_A"
    entities.append({"raw_id": decoy_a_raw, "canonical_id": "CANON_DECOY_A", "name": "Elena Rostova", "type": "INDIVIDUAL", "country": "CY"})
    identity_links.append({"from_entity": decoy_a_raw, "to_identifier": mastermind_device, "rel_type": "LOGGED_IN_FROM"}) # OPSEC FAILURE
    
    decoy_b_raw = "RAW_DECOY_B"
    entities.append({"raw_id": decoy_b_raw, "canonical_id": "CANON_DECOY_B", "name": "Pavel Ivan", "type": "INDIVIDUAL", "country": "VG"})
    identity_links.append({"from_entity": decoy_b_raw, "to_identifier": mastermind_device, "rel_type": "LOGGED_IN_FROM"}) # OPSEC FAILURE

    identifiers.append({"id": mastermind_device, "type": "DEVICE"})

    # The Shells
    shells = [
        {"raw_id": "SHELL_A", "canonical_id": "SHELL_A", "name": "Apex Global Trading", "type": "COMPANY", "country": "CY"},
        {"raw_id": "SHELL_B", "canonical_id": "SHELL_B", "name": "Nexus Offshore Services", "type": "COMPANY", "country": "VG"},
        {"raw_id": "SHELL_C", "canonical_id": "SHELL_C", "name": "Vanguard Holdings", "type": "COMPANY", "country": "PA"}
    ]
    entities.extend(shells)

    return pd.DataFrame(entities), pd.DataFrame(identifiers), pd.DataFrame(identity_links), decoy_a_raw, decoy_b_raw

# ==========================================
# 3. CORPORATE STRUCTURE (Layering)
# ==========================================
def generate_corporate_links(df_entities, decoy_a, decoy_b):
    links = []
    
    # Decoys direct the shells (Mastermind's name is nowhere on the paperwork)
    links.append({"from_entity": decoy_a, "to_entity": "SHELL_A", "rel_type": "DIRECTOR_OF"})
    links.append({"from_entity": decoy_b, "to_entity": "SHELL_B", "rel_type": "DIRECTOR_OF"})
    
    # Shell A actually owns Shell C (Multi-layer corporate structure)
    links.append({"from_entity": "SHELL_A", "to_entity": "SHELL_C", "rel_type": "OWNS_SHARES_IN"})
    
    return pd.DataFrame(links)

# ==========================================
# 4. TRANSACTIONS
# ==========================================
def generate_transactions(df_entities, num_normal_txns=800):
    txns = []
    start_date = datetime(2026, 4, 1)
    raw_ids = df_entities['raw_id'].tolist()
    
    # Normal noise
    for _ in range(num_normal_txns):
        txns.append({
            "txn_id": f"TXN_{uuid.uuid4().hex[:10]}", "timestamp": start_date + timedelta(minutes=random.randint(1, 40000)),
            "from_entity": random.choice(raw_ids), "to_entity": random.choice(raw_ids), "amount_usd": round(random.uniform(50, 3000), 2), 
            "channel": "SWIFT", "is_laundering": False
        })

    # The Laundering Loop (routed through the shells)
    loop_time = start_date + timedelta(days=10)
    cycle = [("SHELL_A", "SHELL_B"), ("SHELL_B", "SHELL_C"), ("SHELL_C", "SHELL_A")]
    for sender, receiver in cycle:
        loop_time += timedelta(hours=random.randint(2, 12)) 
        txns.append({
            "txn_id": f"TXN_LOOP_{uuid.uuid4().hex[:6]}", "timestamp": loop_time,
            "from_entity": sender, "to_entity": receiver, "amount_usd": round(random.uniform(43000, 48000), 2), 
            "channel": "SWIFT", "is_laundering": True
        })

    return pd.DataFrame(txns)

# ==========================================
# EXECUTION
# ==========================================
if __name__ == "__main__":
    print("🚀 Generating Messy, Adversarial AML Data...")
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    ROOT_DIR = os.path.dirname(SCRIPT_DIR)
    output_dir = os.path.join(ROOT_DIR, "data", "raw")
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. Generate core tables
    df_entities, df_identifiers, df_id_links, decoy_a, decoy_b = generate_adversarial_data()
    df_corp = generate_corporate_links(df_entities, decoy_a, decoy_b)
    df_txns = generate_transactions(df_entities)
    
    # 2. Save
    df_entities.to_csv(os.path.join(output_dir, "aml_entities_raw.csv"), index=False)
    df_identifiers.to_csv(os.path.join(output_dir, "aml_identifiers.csv"), index=False)
    
    # Combine identity links and corporate links into one standard relationships file for easier Neo4j loading
    df_all_rels = pd.concat([df_id_links, df_corp], ignore_index=True)
    df_all_rels.to_csv(os.path.join(output_dir, "aml_relationships.csv"), index=False)
    
    df_txns = df_txns.sort_values(by="timestamp").reset_index(drop=True)
    df_txns.to_csv(os.path.join(output_dir, "aml_transactions.csv"), index=False)
    
    print(f"✨ Success! Generated {len(df_entities)} messy entities and {len(df_identifiers)} PII identifiers.")
