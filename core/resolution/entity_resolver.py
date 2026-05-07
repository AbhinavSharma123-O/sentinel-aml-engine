import os
import pandas as pd
import json
from difflib import SequenceMatcher
from itertools import combinations

class MatrixResolver:
    def __init__(self):
        self.edges = []

    def string_sim(self, a, b):
        return SequenceMatcher(None, str(a).lower(), str(b).lower()).ratio()

    def generate_resolution_matrix(self, df_entities, df_rels):
        print("🧠 Booting Matrix Resolution Engine...")
        
        # 1. Map PII to Entities for fast lookup
        # Dictionary: {entity_id: set(devices/phones)}
        pii_map = {}
        pii_rels = df_rels[df_rels['rel_type'].isin(['HAS_PHONE', 'LOGGED_IN_FROM'])]
        for _, row in pii_rels.iterrows():
            ent = row['from_entity']
            ident = row['to_identifier']
            if ent not in pii_map: pii_map[ent] = set()
            pii_map[ent].add(ident)

        # 2. Extract operational data (ignoring canonical_id)
        records = df_entities.to_dict('records')
        
        print(f"🔍 Analyzing {len(records)} entities for probabilistic overlaps...")
        
        # 3. Pairwise Evaluation Matrix
        for e1, e2 in combinations(records, 2):
            # Only compare same types to save compute
            if e1['type'] != e2['type']: continue
            
            # --- FEATURE EXTRACTION ---
            name_score = self.string_sim(e1['name'], e2['name'])
            country_match = 1 if e1['country'] == e2['country'] else 0
            
            pii_1 = pii_map.get(e1['raw_id'], set())
            pii_2 = pii_map.get(e2['raw_id'], set())
            shared_pii = pii_1.intersection(pii_2)
            has_shared_pii = len(shared_pii) > 0

            # --- ALGORITHMIC SCORING & DECISIONING ---
            final_score = 0.0
            edge_type = None
            reasons = {}

            # Scenario A: Identity Resolution (Name-driven)
            if name_score > 0.70:
                base_score = name_score
                reasons["name_similarity"] = round(name_score, 2)
                
                if country_match:
                    base_score = min(1.0, base_score + 0.05)
                    reasons["country_match"] = True
                else:
                    base_score -= 0.15 # PENALTY: Different countries
                    reasons["country_mismatch_penalty"] = -0.15
                    
                final_score = round(base_score, 2)
                
                # Thresholding
                if final_score >= 0.90:
                    edge_type = "SAME_PERSON"
                elif final_score >= 0.75:
                    edge_type = "POTENTIAL_MATCH"

            # Scenario B: OPSEC Failure (PII-driven, supersedes name differences)
            if has_shared_pii and name_score < 0.70:
                final_score = 0.95
                edge_type = "SHARED_PII_NETWORK"
                reasons["shared_identifiers"] = list(shared_pii)
                reasons["opsec_failure"] = True

            # --- RECORD THE INTELLIGENCE ---
            if edge_type:
                self.edges.append({
                    "source_id": e1['raw_id'],
                    "source_name": e1['name'],
                    "target_id": e2['raw_id'],
                    "target_name": e2['name'],
                    "edge_type": edge_type,
                    "confidence_score": final_score,
                    "explainability": json.dumps(reasons)
                })

        return pd.DataFrame(self.edges)

if __name__ == "__main__":
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    ROOT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
    
    input_entities = os.path.join(ROOT_DIR, "data", "raw", "aml_entities_raw.csv")
    input_rels = os.path.join(ROOT_DIR, "data", "raw", "aml_relationships.csv")
    output_dir = os.path.join(ROOT_DIR, "data", "processed")
    os.makedirs(output_dir, exist_ok=True)

    df_entities = pd.read_csv(input_entities)
    df_rels = pd.read_csv(input_rels)

    resolver = MatrixResolver()
    df_resolved_edges = resolver.generate_resolution_matrix(df_entities, df_rels)
    
    out_path = os.path.join(output_dir, "er_intelligence_edges.csv")
    df_resolved_edges.to_csv(out_path, index=False)
    
    # --- INTELLIGENCE REPORT ---
    print("\n📊 --- MATRIX RESOLUTION REPORT ---")
    print(f"Total High-Confidence Merges (SAME_PERSON): {len(df_resolved_edges[df_resolved_edges['edge_type'] == 'SAME_PERSON'])}")
    print(f"Total Human Reviews Required (POTENTIAL_MATCH): {len(df_resolved_edges[df_resolved_edges['edge_type'] == 'POTENTIAL_MATCH'])}")
    print(f"Total Covert Networks Detected (SHARED_PII_NETWORK): {len(df_resolved_edges[df_resolved_edges['edge_type'] == 'SHARED_PII_NETWORK'])}")
    
    # Peek at the explainability
    print("\n🔍 Sample Explainability Audit Trail:")
    sample = df_resolved_edges.sample(min(3, len(df_resolved_edges)))
    for _, row in sample.iterrows():
        print(f"[{row['edge_type']}] Score: {row['confidence_score']} | {row['source_name']} <-> {row['target_name']}")
        print(f"    Reasoning: {row['explainability']}")
