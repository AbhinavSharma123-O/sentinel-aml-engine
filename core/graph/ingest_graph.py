import os
import pandas as pd
from neo4j import GraphDatabase

class GraphIngestor:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def setup_database(self):
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
            print("🗑️ Cleared old graph data.")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (i:Identifier) REQUIRE i.id IS UNIQUE")
            print("🔒 Enforced unique ID constraints.")

    def ingest_entities(self, df):
        query = """
        UNWIND $rows AS row
        MERGE (e:Entity {id: row.raw_id})
        SET e.name = row.name,
            e.type = row.type,
            e.country = row.country
        """
        with self.driver.session() as session:
            session.run(query, rows=df.to_dict('records'))
        print(f"✅ Ingested {len(df)} Raw Entities.")

    def ingest_identifiers(self, df):
        query = """
        UNWIND $rows AS row
        MERGE (i:Identifier {id: row.id})
        SET i.type = row.type
        """
        with self.driver.session() as session:
            session.run(query, rows=df.to_dict('records'))
        print(f"✅ Ingested {len(df)} Contextual Identifiers.")

    def ingest_relationships(self, df):
        df = df.fillna("")
        id_links = df[df['to_identifier'] != ""]
        corp_links = df[df['to_entity'] != ""]

        with self.driver.session() as session:
            session.run("""
                UNWIND $rows AS row
                MATCH (ent:Entity {id: row.from_entity})
                MATCH (ident:Identifier {id: row.to_identifier})
                CALL apoc.create.relationship(ent, row.rel_type, {}, ident) YIELD rel
                RETURN count(rel)
            """, rows=id_links.to_dict('records'))
            
            session.run("""
                UNWIND $rows AS row
                MATCH (ent1:Entity {id: row.from_entity})
                MATCH (ent2:Entity {id: row.to_entity})
                CALL apoc.create.relationship(ent1, row.rel_type, {}, ent2) YIELD rel
                RETURN count(rel)
            """, rows=corp_links.to_dict('records'))
        print(f"✅ Ingested {len(df)} Deterministic Links (Corporate & PII).")

    def ingest_intelligence_edges(self, df):
        """Injects the Probabilistic Matrix from our ER Engine."""
        query = """
        UNWIND $rows AS row
        MATCH (source:Entity {id: row.source_id})
        MATCH (target:Entity {id: row.target_id})
        CALL apoc.create.relationship(source, row.edge_type, 
            {confidence: toFloat(row.confidence_score), explainability: row.explainability}, target) YIELD rel
        RETURN count(rel)
        """
        with self.driver.session() as session:
            session.run(query, rows=df.to_dict('records'))
        print(f"🧠 Ingested {len(df)} AI-Generated Intelligence Edges.")

    def ingest_transactions(self, df):
        query = """
        UNWIND $rows AS row
        MATCH (sender:Entity {id: row.from_entity})
        MATCH (receiver:Entity {id: row.to_entity})
        MERGE (sender)-[t:TRANSFERRED_TO {txn_id: row.txn_id}]->(receiver)
        SET t.amount = toFloat(row.amount_usd),
            t.timestamp = row.timestamp,
            t.channel = row.channel,
            t.is_laundering = toBoolean(row.is_laundering)
        """
        with self.driver.session() as session:
            session.run(query, rows=df.to_dict('records'))
        print(f"💸 Ingested {len(df)} Financial Transactions.")

if __name__ == "__main__":
    print("🚀 Initializing Matrix Graph Ingestion...")
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    ROOT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
    
    paths = {
        "entities": os.path.join(ROOT_DIR, "data", "raw", "aml_entities_raw.csv"),
        "identifiers": os.path.join(ROOT_DIR, "data", "raw", "aml_identifiers.csv"),
        "rels": os.path.join(ROOT_DIR, "data", "raw", "aml_relationships.csv"),
        "intelligence": os.path.join(ROOT_DIR, "data", "processed", "er_intelligence_edges.csv"),
        "txns": os.path.join(ROOT_DIR, "data", "raw", "aml_transactions.csv")
    }

    ingestor = GraphIngestor("bolt://localhost:7687", "neo4j", "sentinel_password123")

    try:
        ingestor.setup_database()
        ingestor.ingest_entities(pd.read_csv(paths["entities"]))
        ingestor.ingest_identifiers(pd.read_csv(paths["identifiers"]))
        ingestor.ingest_relationships(pd.read_csv(paths["rels"]))
        ingestor.ingest_intelligence_edges(pd.read_csv(paths["intelligence"]))
        ingestor.ingest_transactions(pd.read_csv(paths["txns"]))
        print("✨ Next-Gen AML Graph Ready. Open http://localhost:7474")
    finally:
        ingestor.close()
