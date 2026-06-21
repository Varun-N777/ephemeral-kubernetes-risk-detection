import sqlite3
import json
import time
import uuid
import sys
import random
import argparse
from datetime import datetime

def generate_ttl(resource_name, is_anomaly=False):
    if is_anomaly or 'crypto' in str(resource_name) or 'privileged' in str(resource_name):
        return int(random.uniform(10, 90))
    if 'ci-pipeline' in str(resource_name):
        return int(random.gauss(45, 15))
    elif 'autoscale' in str(resource_name):
        return int(random.gauss(600, 120))
    elif 'job' in str(resource_name):
        return int(random.gauss(300, 90))
    elif 'debug' in str(resource_name):
        return int(random.gauss(1200, 400))
    else:
        return int(random.gauss(180, 60))

def inject_scenario(scenario_type):
    print(f"Injecting Validation Scenario: {scenario_type}")
    conn = sqlite3.connect("soc_stream.db")
    cursor = conn.cursor()
    
    scenario_id = f"SCENARIO-{scenario_type}-{uuid.uuid4().hex[:6]}"
    attacker_identity = f"service-account-{random.randint(100, 999)}"
    namespace = f"namespace-{random.randint(1, 20)}"
    ts_now = datetime.now()
    
    def insert_events(events):
        for ts, source, ev in events:
            ev['scenario_id'] = scenario_id
            if 'ttl' not in ev:
                ev['ttl'] = max(1, generate_ttl(ev.get('resource', ''), is_anomaly=(scenario_type != 'NORMAL_OPERATIONS')))
            cursor.execute("INSERT INTO events (timestamp, source, event_data) VALUES (?, ?, ?)", (ts, source, json.dumps(ev)))
        conn.commit()

    if scenario_type == 'NORMAL_OPERATIONS':
        events = []
        for i in range(15):
            events.append((
                ts_now.isoformat(), 'kubernetes_audit', 
                {'log_id': str(uuid.uuid4()), 'action': 'PodCreate', 'identity': 'ci-runner', 'resource': f"ci-pipeline-{random.randint(1000, 9999)}", 'namespace': 'ci-cd', 'pod_labels': {}, 'is_privileged': False, 'owner_kind': 'Job'}
            ))
        insert_events(events)

    elif scenario_type == 'CREDENTIAL_ABUSE':
        insert_events([(
            ts_now.isoformat(), 'aws_cloudtrail',
            {'log_id': str(uuid.uuid4()), 'action': 'ConsoleLogin', 'identity': attacker_identity, 'source_ip': '185.15.2.2', 'mfa_used': False, 'region': 'us-east-1'}
        )])

    elif scenario_type == 'CRYPTO_MINING_BURST':
        # The full killchain representation for maximum effect
        insert_events([(
            ts_now.isoformat(), 'aws_cloudtrail',
            {'log_id': str(uuid.uuid4()), 'action': 'ConsoleLogin', 'identity': attacker_identity, 'source_ip': '185.15.2.2', 'mfa_used': False, 'region': 'us-east-1'}
        )])
        time.sleep(1)
        insert_events([
            (ts_now.isoformat(), 'kubernetes_audit', {'log_id': str(uuid.uuid4()), 'action': 'CreateToken', 'identity': attacker_identity, 'resource': 'admin-token', 'namespace': namespace, 'status': 'SUCCESS'}),
            (ts_now.isoformat(), 'kubernetes_audit', {'log_id': str(uuid.uuid4()), 'action': 'PodCreate', 'identity': attacker_identity, 'resource': 'privileged-shell-pod', 'namespace': namespace, 'pod_labels': {}, 'is_privileged': True, 'owner_kind': None})
        ])
        time.sleep(1)
        burst_events = []
        for i in range(25):
            burst_events.append((ts_now.isoformat(), 'kubernetes_audit', {'log_id': str(uuid.uuid4()), 'action': 'PodCreate', 'identity': attacker_identity, 'resource': f"crypto-miner-pod-{random.randint(1000, 9999)}", 'namespace': namespace, 'pod_labels': {'app': 'test'}, 'is_privileged': False, 'owner_kind': None}))
        insert_events(burst_events)
        time.sleep(1)
        insert_events([(
            ts_now.isoformat(), 'aws_cloudtrail',
            {'log_id': str(uuid.uuid4()), 'action': 'PutObject', 'identity': attacker_identity, 'resource': 's3://rogue-exfil-bucket-999', 'namespace': namespace, 'bytes_transferred': 5000000000, 'publicly_exposed': True}
        )])

    elif scenario_type == 'PUBLIC_EXPOSURE':
        insert_events([(
            ts_now.isoformat(), 'kubernetes_audit',
            {'log_id': str(uuid.uuid4()), 'action': 'CreateService', 'identity': attacker_identity, 'resource': f"exposed-service-{random.randint(100, 999)}", 'namespace': namespace, 'is_privileged': False, 'publicly_exposed': True, 'owner_kind': 'None'}
        )])

    conn.close()
    print(f"Scenario {scenario_type} injection complete. Assigned Scenario ID: {scenario_id}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--scenario', type=str, required=True, choices=['NORMAL_OPERATIONS', 'CREDENTIAL_ABUSE', 'CRYPTO_MINING_BURST', 'PUBLIC_EXPOSURE'])
    args = parser.parse_args()
    inject_scenario(args.scenario)
