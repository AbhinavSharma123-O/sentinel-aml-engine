from neo4j import GraphDatabase

URI  = "bolt://127.0.0.1:7687"
AUTH = ("neo4j", "sentinel_password123")

def seed_database():
    driver = GraphDatabase.driver(URI, auth=AUTH)

    wipe_query = "MATCH (n) DETACH DELETE n"

    create_query = """
    // ══════════════════════════════════════════════════
    // SYNDICATE 1: The Original Corporate Layering Ring
    // Structure: Individual → Device → Account → Shell → Clean Vendor
    // ══════════════════════════════════════════════════
    CREATE (decoy_a:Entity  {id: 'RAW_DECOY_A',    type: 'INDIVIDUAL'})
    CREATE (decoy_b:Entity  {id: 'RAW_DECOY_B',    type: 'INDIVIDUAL'})
    CREATE (device_99:Entity {id: 'DEVICE_99',     type: 'DEVICE'})
    CREATE (offshore:Entity {id: 'OFFSHORE_ACC_1', type: 'ACCOUNT'})
    CREATE (shell:Entity    {id: 'SHELL_CORP_X',   type: 'COMPANY'})
    CREATE (clean:Entity    {id: 'CLEAN_VENDOR',   type: 'COMPANY'})

    CREATE (decoy_a)-[:SHARED_PII_NETWORK {type: 'SHARED_DEVICE'}]->(device_99)
    CREATE (decoy_b)-[:SHARED_PII_NETWORK {type: 'SHARED_DEVICE'}]->(device_99)
    CREATE (device_99)-[:SHARED_PII_NETWORK {type: 'SAME_IP'}]->(offshore)
    CREATE (offshore)-[:SHARED_PII_NETWORK {type: 'TRANSFERRED_TO'}]->(shell)
    CREATE (decoy_a)-[:SHARED_PII_NETWORK {type: 'TRANSFERRED_TO'}]->(clean)
    CREATE (shell)-[:SHARED_PII_NETWORK {type: 'TRANSFERRED_TO'}]->(decoy_a)

    // ══════════════════════════════════════════════════
    // SYNDICATE 2: The Smurfing / Structuring Network
    // Structure: Multiple mule accounts → Aggregator → Crypto Exchange
    // Bug #4 FIX: Added MULE_ACC_03 and CRYPTO_EXCHANGE_Z (were missing)
    // ══════════════════════════════════════════════════
    CREATE (mule1:Entity    {id: 'MULE_ACC_01',      type: 'ACCOUNT'})
    CREATE (mule2:Entity    {id: 'MULE_ACC_02',      type: 'ACCOUNT'})
    CREATE (mule3:Entity    {id: 'MULE_ACC_03',      type: 'ACCOUNT'})
    CREATE (aggregator:Entity {id: 'AGGREGATOR_NODE', type: 'ACCOUNT'})
    CREATE (crypto:Entity   {id: 'CRYPTO_EXCHANGE_Z', type: 'COMPANY'})
    CREATE (proxy:Entity    {id: 'PROXY_AGGREGATOR_NODE', type: 'DEVICE'})

    CREATE (mule1)-[:SHARED_PII_NETWORK {type: 'WIRE'}]->(aggregator)
    CREATE (mule2)-[:SHARED_PII_NETWORK {type: 'WIRE'}]->(aggregator)
    CREATE (mule3)-[:SHARED_PII_NETWORK {type: 'WIRE'}]->(aggregator)
    CREATE (aggregator)-[:SHARED_PII_NETWORK {type: 'SHARED_DEVICE'}]->(proxy)
    CREATE (aggregator)-[:TRANSFERRED_TO {type: 'CRYPTO_SWEEP'}]->(crypto)

    // ══════════════════════════════════════════════════
    // SYNDICATE 3: Corporate Fronts & Beneficial Ownership
    // Structure: Offshore Trust → Holding → Front Corp → Wire → Sister Corp
    //            Director controls both front corp and sister corp (conflict)
    // ══════════════════════════════════════════════════
    CREATE (front_corp:Entity   {id: 'GLOBAL_TRADE_LLC',  type: 'COMPANY'})
    CREATE (director1:Entity    {id: 'JOHN_DOE',          type: 'INDIVIDUAL'})
    CREATE (holding_co:Entity   {id: 'APEX_HOLDINGS',     type: 'COMPANY'})
    CREATE (offshore_trust:Entity {id: 'CAYMAN_TRUST_99', type: 'COMPANY'})
    CREATE (sister_corp:Entity  {id: 'TECH_SOLUTIONS_LTD', type: 'COMPANY'})

    CREATE (director1)-[:DIRECTOR_OF]->(front_corp)
    CREATE (director1)-[:DIRECTOR_OF]->(sister_corp)
    CREATE (holding_co)-[:OWNS_80_PERCENT]->(front_corp)
    CREATE (offshore_trust)-[:OWNS_100_PERCENT]->(holding_co)
    CREATE (front_corp)-[:HIGH_VALUE_WIRE]->(sister_corp)
    CREATE (offshore_trust)-[:SHARED_PII_NETWORK {type: 'SHARED_DEVICE'}]->(holding_co)
    """

    try:
        with driver.session() as session:
            print("⏳ Wiping existing graph data...")
            session.run(wipe_query)

            print("⏳ Seeding 3 criminal syndicates...")
            session.run(create_query)

        print()
        print("✅ Neo4j seeded successfully. Active syndicates:")
        print("   Syndicate 1 — Corporate Layering Ring   (RAW_DECOY_A/B → DEVICE_99 → SHELL_CORP_X)")
        print("   Syndicate 2 — Smurfing Network          (MULE_ACC_01/02/03 → AGGREGATOR → CRYPTO_EXCHANGE_Z)")
        print("   Syndicate 3 — Beneficial Ownership Ring (CAYMAN_TRUST_99 → APEX_HOLDINGS → GLOBAL_TRADE_LLC)")
        print()
        print("All simulator nodes now have matching graph entries.")

    except Exception as e:
        print(f"❌ Seeding failed: {e}")
    finally:
        driver.close()


if __name__ == "__main__":
    seed_database()
