import time
import random
import json
from stream_producer import setup_db, generate_event
from stream_consumer import process_batch

def run_single_process_demo():
    print("Starting Demo-Safe Single-Process Orchestrator... (Press Ctrl+C to stop)")
    conn = setup_db()
    cursor = conn.cursor()
    
    burst_mode = False
    burst_count = 0
    loop_count = 0

    try:
        while True:
            # 1. GENERATE EVENTS (Producer Logic)
            events_to_gen = random.randint(1, 3) if not burst_mode else random.randint(5, 10)
            
            for _ in range(events_to_gen):
                ts, source, event_data = generate_event()
                cursor.execute(
                    "INSERT INTO events (timestamp, source, event_data) VALUES (?, ?, ?)",
                    (ts, source, json.dumps(event_data))
                )
            conn.commit()
            
            if burst_mode:
                burst_count -= events_to_gen
                if burst_count <= 0:
                    burst_mode = False
            else:
                if random.random() < 0.05: 
                    burst_mode = True
                    burst_count = random.randint(15, 30)
            
            # 2. PROCESS EVENTS (Consumer Logic)
            process_batch()
            
            # 3. SLEEP (Throttle for dashboard and stability)
            time.sleep(random.uniform(1.0, 2.0))
            
    except KeyboardInterrupt:
        print("Stopping Demo-Safe Orchestrator.")
    finally:
        conn.close()

if __name__ == "__main__":
    run_single_process_demo()
