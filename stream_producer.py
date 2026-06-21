import sqlite3
import json
import random
import uuid
import time
from datetime import datetime, timedelta

def generate_ttl(resource_name, is_anomaly=False):
    if is_anomaly or 'crypto' in str(resource_name) or 'privileged' in str(resource_name):
        return max(1, int(random.gauss(75, 5))) # Distinct attack spike
    if 'ci-pipeline' in str(resource_name):
        return max(1, int(random.gauss(15, 5))) # Massive spike on far left
    elif 'autoscale' in str(resource_name):
        return max(1, int(random.gauss(900, 200)))
    elif 'job' in str(resource_name):
        return max(1, int(random.gauss(165, 40))) # Moderate mound in the middle
    elif 'debug' in str(resource_name):
        return max(1, int(random.gauss(1800, 300)))
    else:
        return max(1, int(random.gauss(180, 60)))

def setup_db():
    conn = sqlite3.connect("soc_stream.db")
    cursor = conn.cursor()
    # Events stream
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME,
            source TEXT,
            event_data TEXT,
            processed BOOLEAN DEFAULT 0
        )
    ''')
    # Incidents table for dashboard
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS incidents (
            incident_id TEXT PRIMARY KEY,
            start_time DATETIME,
            end_time DATETIME,
            severity TEXT,
            risk_score REAL,
            signal_types TEXT,
            principals TEXT,
            namespaces TEXT,
            narrative TEXT,
            alerts_json TEXT,
            incident_status TEXT DEFAULT 'OPEN',
            owner TEXT DEFAULT 'Unassigned',
            resolution TEXT,
            score_breakdown TEXT
        )
    ''')
    # Metrics table for dashboard
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            total_events INTEGER DEFAULT 0,
            ephemeral_count INTEGER DEFAULT 0,
            ground_truth_ephemeral_count INTEGER DEFAULT 0,
            alert_count INTEGER DEFAULT 0,
            incident_count INTEGER DEFAULT 0
        )
    ''')
    # Ensure row 1 exists
    cursor.execute("INSERT OR IGNORE INTO metrics (id) VALUES (1)")
    conn.commit()
    return conn

def generate_event():
    # Baseline Anomaly Mix Generation Logic
    # Legitimate CI/CD bursts: ~45%
    # Routine ephemeral lifecycle: ~35%
    # Unexpected identity/session activity: ~6%
    # Public exposure of ephemeral compute: ~4%
    # Resource hijacking (crypto mining bursts): ~10% (Handled externally by trigger_kill_chain)
    
    # We will use random.choices to enforce these weights exactly on a per-event basis
    event_category = random.choices(
        ['routine', 'ci_cd_burst', 'identity_anomaly', 'public_exposure'],
        weights=[35, 45, 6, 4],
        k=1
    )[0]

    ts = datetime.now() - timedelta(minutes=random.randint(0, 30))
    source = random.choice(['aws_cloudtrail', 'kubernetes_audit'])
    
    event = {
        'log_id': str(uuid.uuid4()),
        'action': 'Unknown',
        'identity': f"service-account-{random.randint(1, 100)}",
        'namespace': f"namespace-{random.randint(1, 100)}"
    }

    if event_category == 'routine':
        event['action'] = random.choice(['PodDelete', 'RunInstances'])
        event['resource'] = f"tmp-job-{random.randint(100, 999)}"
        event['is_privileged'] = False
        event['publicly_exposed'] = False
        event['owner_kind'] = 'Job'

    elif event_category == 'ci_cd_burst':
        # Simulated legitimate bursts
        event['action'] = 'PodCreate'
        event['resource'] = f"ci-pipeline-{random.randint(1000, 9999)}"
        event['is_privileged'] = False
        event['publicly_exposed'] = False
        event['owner_kind'] = 'ReplicaSet'

    elif event_category == 'identity_anomaly':
        event['action'] = 'ConsoleLogin'
        event['source_ip'] = f"{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}"
        event['mfa_used'] = False
        event['region'] = 'us-east-1'
        if 'namespace' in event:
            del event['namespace']

    elif event_category == 'public_exposure':
        event['action'] = 'CreateService'
        event['resource'] = f"exposed-service-{random.randint(100, 999)}"
        event['is_privileged'] = False
        event['publicly_exposed'] = True
        event['owner_kind'] = 'None'

    event['ttl'] = max(1, generate_ttl(event.get('resource', ''), is_anomaly=(event_category in ['identity_anomaly', 'public_exposure'])))

    return ts.isoformat(), source, event




def seed_historical_data(cursor, conn):
    # Check if we already have enough data
    cursor.execute("SELECT total_events FROM metrics WHERE id = 1")
    row = cursor.fetchone()
    if row and row[0] >= 1500:
        return

    print("Seeding historical data to meet minimum hackathon dataset requirements (1,500+ events)...")
    
    # Requirement: 500-1000 Cloud, 500-1000 K8s, 200-500 Identity
    # We will generate: 800 Cloud, 800 K8s, 350 Identity = 1950 events total
    cloud_count = 800
    k8s_count = 800
    id_count = 350
    
    events_to_insert = []
    ground_truth_eph = 0
    
    now = datetime.now()
    
    def create_batch(count, source_pool, is_identity=False):
        batch = []
        g_eph = 0
        for _ in range(count):
            # Enforce anomaly mix
            # Crypto Mining (Resource Hijacking): 6.5%
            # Public Exposure: 4%
            # Identity Anomaly: 6.5%
            # Legitimate CI/CD: 45%
            # Routine Ephemeral: 38%
            cat_weights = [38, 45, 6.5, 4, 6.5]
            categories = ['routine', 'ci_cd_burst', 'identity_anomaly', 'public_exposure', 'crypto_mining']
            
            if is_identity:
                # Identity logs are heavily identity_anomaly or routine logins
                cat_weights = [50, 0, 50, 0, 0]
                
            event_category = random.choices(categories, weights=cat_weights, k=1)[0]
            
            # Backdate over the last 30 minutes
            ts = now - timedelta(minutes=random.uniform(1, 30))
            source = random.choice(source_pool)
            
            event = {
                'log_id': str(uuid.uuid4()),
                'action': 'Unknown',
                'identity': f"service-account-{random.randint(1, 100)}",
                'namespace': f"namespace-{random.randint(1, 100)}"
            }

            if event_category == 'routine':
                event['action'] = random.choice(['PodDelete', 'RunInstances', 'AssumeRole'])
                event['resource'] = f"tmp-job-{random.randint(100, 999)}"
                event['is_privileged'] = False
                event['publicly_exposed'] = False
                event['owner_kind'] = 'Job'
            elif event_category == 'ci_cd_burst':
                event['action'] = 'PodCreate'
                event['resource'] = f"ci-pipeline-{random.randint(1000, 9999)}"
                event['is_privileged'] = False
                event['publicly_exposed'] = False
                event['owner_kind'] = 'ReplicaSet'
            elif event_category == 'identity_anomaly':
                event['action'] = 'ConsoleLogin'
                event['source_ip'] = f"{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}"
                event['mfa_used'] = False
                event['region'] = 'us-east-1'
                if 'namespace' in event:
                    del event['namespace']
            elif event_category == 'public_exposure':
                event['action'] = 'CreateService'
                event['resource'] = f"exposed-service-{random.randint(100, 999)}"
                event['is_privileged'] = False
                event['publicly_exposed'] = True
                event['owner_kind'] = 'None'
            elif event_category == 'crypto_mining':
                event['action'] = 'PodCreate' if 'kubernetes' in source else 'RunInstances'
                event['resource'] = f"crypto-miner-{random.randint(1, 999)}"
                event['is_privileged'] = True
                event['publicly_exposed'] = False
                event['owner_kind'] = 'None'

            event['ttl'] = max(1, generate_ttl(event.get('resource', ''), is_anomaly=(event_category in ['identity_anomaly', 'public_exposure', 'crypto_mining'])))
            
            if event.get('owner_kind') in ['Job', 'ReplicaSet'] or event.get('action') == 'PodCreate':
                g_eph += 1
                
            batch.append((ts.isoformat(), source, json.dumps(event)))
        return batch, g_eph

    cloud_batch, cloud_eph = create_batch(cloud_count, ['aws_cloudtrail'])
    k8s_batch, k8s_eph = create_batch(k8s_count, ['kubernetes_audit'])
    id_batch, id_eph = create_batch(id_count, ['aws_cloudtrail', 'identity_provider'], is_identity=True)
    
    all_events = cloud_batch + k8s_batch + id_batch
    # Sort by timestamp chronologically
    all_events.sort(key=lambda x: x[0])
    
    ground_truth_eph = cloud_eph + k8s_eph + id_eph
    
    cursor.executemany("INSERT INTO events (timestamp, source, event_data) VALUES (?, ?, ?)", all_events)
    cursor.execute("UPDATE metrics SET total_events = total_events + ?, ground_truth_ephemeral_count = ground_truth_ephemeral_count + ? WHERE id = 1", (len(all_events), ground_truth_eph))
    conn.commit()
    print(f"Seeded {len(all_events)} historical events into SQLite.")
    
    # Write physical sample files for hackathon submission
    import os
    os.makedirs('data', exist_ok=True)
    
    def write_payload_file(filename, batch):
        payloads = []
        for ts, source, ev_json in batch:
            d = json.loads(ev_json)
            d['timestamp'] = ts
            d['source'] = source
            payloads.append(d)
        with open(os.path.join('data', filename), 'w') as f:
            json.dump(payloads, f, indent=2)
            
    write_payload_file('cloud_audit_logs.json', cloud_batch)
    write_payload_file('kubernetes_events.json', k8s_batch)
    write_payload_file('identity_session_logs.json', id_batch)
    print("Exported raw static payload files to data/ directory.")

def run_producer():
    print("Starting Stream Producer... (Press Ctrl+C to stop)")
    conn = setup_db()
    cursor = conn.cursor()
    
    seed_historical_data(cursor, conn)

    
    # We will occasionally trigger a burst
    burst_mode = False
    burst_count = 0
    burst_source = None
    burst_type = None

    try:
        while True:
            # Generate 1 to 3 events per loop safely
            events_to_gen = random.randint(1, 3) if not burst_mode else random.randint(5, 10)
            
            ground_truth_eph_generated = 0
            for _ in range(events_to_gen):
                ts, source, event_data = generate_event()
                # Count ground truth ephemeral. Let's assume CI/CD bursts, Jobs, and short-lived anomalous pods are ephemeral.
                if event_data.get('owner_kind') in ['Job', 'ReplicaSet'] or event_data.get('action') == 'PodCreate':
                    ground_truth_eph_generated += 1
                    
                cursor.execute(
                    "INSERT INTO events (timestamp, source, event_data) VALUES (?, ?, ?)",
                    (ts, source, json.dumps(event_data))
                )
            
            cursor.execute("UPDATE metrics SET ground_truth_ephemeral_count = ground_truth_ephemeral_count + ? WHERE id = 1", (ground_truth_eph_generated,))
            conn.commit()
            
            # Burst logic
            if burst_mode:
                burst_count -= events_to_gen
                if burst_count <= 0:
                    burst_mode = False
            else:
                if random.random() < 0.05: # 5% chance per loop to start a burst
                    burst_mode = True
                    burst_count = random.randint(15, 30)
            
            time.sleep(random.uniform(1.0, 2.0))
            
    except KeyboardInterrupt:
        print("Stopping Producer.")
    finally:
        conn.close()

if __name__ == "__main__":
    run_producer()
