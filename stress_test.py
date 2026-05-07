import asyncio
import aiohttp
import time
import random
import uuid

# --- CONFIGURATION ---
API_URL = "http://localhost:8000/api/v1/transactions/score"
TARGET_TPS = 100       # Transactions per second
TEST_DURATION = 30     # How long to run the test in seconds

# --- SYNTHETIC DATA GENERATORS ---
CHANNELS = ["SWIFT", "ACH", "CRYPTO", "INTERNAL_TRANSFER", "WIRE"]
NODE_PREFIXES = ["ACC_", "CORP_", "DEVICE_", "USER_"]

def generate_entity_id():
    """Generates a random entity ID, occasionally picking from a smaller pool to force velocity bursts."""
    if random.random() < 0.2:
        return f"SUSPECT_NODE_{random.randint(1, 5)}"  # High chance of repeat hits
    return f"{random.choice(NODE_PREFIXES)}{random.randint(1000, 9999)}"

def generate_amount():
    """Generates normal amounts, with occasional massive spikes for Placement alerts."""
    if random.random() < 0.05:
        return round(random.uniform(50000, 250000), 2)  # Placement / High Risk
    if random.random() < 0.15:
        return round(random.uniform(9000, 9999), 2)     # Structuring / Smurfing
    return round(random.uniform(10, 5000), 2)           # Normal volume

def generate_payload():
    return {
        "txn_id": f"TXN_{uuid.uuid4().hex[:8].upper()}",
        "sender_id": generate_entity_id(),
        "receiver_id": generate_entity_id(),
        "amount": generate_amount(),
        "channel": random.choice(CHANNELS)
    }

# --- ASYNC WORKER ---
async def send_transaction(session, payload, stats):
    start_time = time.time()
    try:
        async with session.post(API_URL, json=payload) as response:
            if response.status == 200:
                stats['success'] += 1
            else:
                stats['failed'] += 1
    except Exception:
        stats['failed'] += 1
    finally:
        stats['latencies'].append(time.time() - start_time)

# --- MAIN LOOP ---
async def run_stress_test():
    print(f"🚀 Starting Sentinel OS Stress Test")
    print(f"Target: {TARGET_TPS} TPS | Duration: {TEST_DURATION} seconds")
    print("-" * 50)
    
    stats = {'success': 0, 'failed': 0, 'latencies': []}
    
    async with aiohttp.ClientSession() as session:
        for second in range(TEST_DURATION):
            start_of_second = time.time()
            
            # Create a batch of tasks for this second
            tasks = [
                send_transaction(session, generate_payload(), stats)
                for _ in range(TARGET_TPS)
            ]
            
            # Fire them off concurrently
            await asyncio.gather(*tasks)
            
            # Sleep if we finished the batch before the second is up
            elapsed = time.time() - start_of_second
            if elapsed < 1.0:
                await asyncio.sleep(1.0 - elapsed)
                
            print(f"Tick {second + 1}/{TEST_DURATION} | Sent {TARGET_TPS} txns")

    # --- RESULTS ---
    total = stats['success'] + stats['failed']
    avg_lat = (sum(stats['latencies']) / len(stats['latencies']) * 1000) if stats['latencies'] else 0
    
    print("\n" + "=" * 50)
    print("🛑 STRESS TEST COMPLETE")
    print("=" * 50)
    print(f"Total Transactions : {total}")
    print(f"Successful Hits    : {stats['success']}")
    print(f"Failed Hits        : {stats['failed']}")
    print(f"Average Latency    : {avg_lat:.2f} ms")

if __name__ == "__main__":
    # Windows specific fix for asyncio
    import sys
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        
    asyncio.run(run_stress_test())