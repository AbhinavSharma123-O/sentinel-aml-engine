import requests
import time
import pandas as pd
import concurrent.futures
from datetime import datetime
import os

API_URL = "http://127.0.0.1:8000/api/v1/transactions/score"

# --- ABSOLUTE PATH FIX ---
# Find exactly where this script lives, go up one folder, and into data/processed
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
TRANSACTIONS_FILE = os.path.join(PROJECT_ROOT, "data", "processed", "transactions.csv")
def send_transaction(row):
    """Sends a single transaction row to the Sentinel API."""
    payload = {
        "txn_id": row['txn_id'],
        "sender_id": row['sender_raw_id'],
        "receiver_id": row['receiver_raw_id'],
        "amount": float(row['amount']),
        "channel": row['channel']
    }

    is_aml = row.get('is_aml_pattern', False)
    txn_type = "🚨 STRIKE" if is_aml else "🟢 NORMAL"

    try:
        start_time = time.time()
        response = requests.post(API_URL, json=payload, timeout=5)
        latency = round((time.time() - start_time) * 1000, 2)
        
        if response.status_code == 200:
            data = response.json()
            decision = data.get("decision", "UNKNOWN")
            score = data.get("risk_score", 0)
            color = "\033[91m" if decision == "BLOCK" else "\033[93m" if decision == "FLAG" else "\033[92m"
            reset = "\033[0m"
            print(f"{txn_type} | {color}[{decision}]{reset} Score: {score:5.2f}/100 | ${payload['amount']:>12,.2f} | {payload['sender_id']:<20} → {payload['receiver_id']:<20} | {latency}ms")
        else:
            print(f"⚡ HTTP {response.status_code} for {payload['txn_id']}")
    except requests.exceptions.ConnectionError:
        print("❌ Connection refused — is the backend running on :8000?")
    except Exception as e:
        print(f"❌ Error: {e}")

def run_firehose(workers=5, playback_speed=1.0):
    """
    Reads the CSV and plays back the transactions.
    playback_speed: Multiplier to speed up or slow down the stream (e.g., 10x faster).
    """
    print("=" * 80)
    print("🌊 SENTINEL HISTORICAL REPLAY ACTIVE")
    print(f"   Target: {API_URL}")
    print(f"   Dataset: {TRANSACTIONS_FILE}")
    print("=" * 80)
    print()

    try:
        df = pd.read_csv(TRANSACTIONS_FILE)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
    except FileNotFoundError:
        print(f"❌ Error: Could not find {TRANSACTIONS_FILE}. Did you run generate_transactions.py?")
        return

    print(f"Loaded {len(df)} transactions. Commencing stream...\n")
    
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=workers)
    
    try:
        for i in range(len(df)):
            row = df.iloc[i]
            
            # Fire the transaction
            executor.submit(send_transaction, row)
            
            # Simulate real-time pacing (optional)
            if i < len(df) - 1:
                current_time = row['timestamp']
                next_time = df.iloc[i+1]['timestamp']
                time_diff_seconds = (next_time - current_time).total_seconds()
                
                # We artificially cap the wait time so you don't wait hours between rows
                wait_time = min(time_diff_seconds / playback_speed, 0.5) 
                if wait_time > 0:
                    time.sleep(wait_time)
                    
    except KeyboardInterrupt:
        print("\n🛑 Firehose terminated by user.")
        executor.shutdown(wait=False)

if __name__ == "__main__":
    # Playback speed of 100 means a 1-hour gap plays out in ~36 seconds
    run_firehose(workers=10, playback_speed=100)
