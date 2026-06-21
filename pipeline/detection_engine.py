import pandas as pd
import numpy as np

def detect_risks(df: pd.DataFrame) -> pd.DataFrame:
    """
    Applies detection heuristics and statistical analysis to generate Layer 2 Risk Alerts.
    Returns a dataframe of alerts.
    
    DETECTION STRATEGY DEFINITIONS:
    1. Baseline Definition: Uses a 30-minute rolling window resampled at 1-minute intervals to evaluate compute creation rates.
    2. Threshold Strategy: Employs dynamic anomaly detection using Z-Scores. A Z-Score > 2.5 indicates a statistical burst.
    3. Severity Weighting Model: 
       - PrivilegedPodNoController (Severity: 0.9)
       - PublicExposure (Severity: 0.85)
       - AnomalousBurst (Severity: 0.8)
       - AnomalousIdentitySession (Severity: 0.75)
       - MissingEphemeralTags (Severity: 0.6)
    """
    if df.empty:
        return pd.DataFrame()

    alerts = []

    # 1. BASELINE DEFINITION
    # We will look at rolling 30-minute windows of 'RunInstances' and 'PodCreate' resampled at 1-minute bins
    creation_events = df[df['action'].isin(['RunInstances', 'PodCreate'])].copy()
    if not creation_events.empty:
        creation_events.set_index('timestamp', inplace=True)
        # Resample to 1-minute bins
        counts = creation_events.resample('1min').size()
        # Calculate rolling mean and std over 30 mins (shifted by 1 to exclude the burst itself from baseline)
        rolling_mean = counts.shift(1).rolling('30min').mean().fillna(counts)
        rolling_std = counts.shift(1).rolling('30min').std().fillna(1.0) # Avoid div by zero
        
        # Calculate Z-score for each bin
        z_scores = (counts - rolling_mean) / rolling_std
        
        # 2. THRESHOLD STRATEGY
        # Identify statistical burst periods dynamically (Z-score > 2.5) instead of static hardcoded thresholds
        burst_times = z_scores[z_scores > 2.5].index

    for idx, row in df.iterrows():
        t = row['timestamp']
        action = str(row.get('action', ''))
        tags = row.get('tags') if pd.notna(row.get('tags')) else {}
        labels = row.get('labels') if pd.notna(row.get('labels')) else {}
        resource = str(row.get('resource', ''))
        controller = row.get('controller_owner')
        p_val = row.get('principal')
        i_val = row.get('identity')
        principal = str(p_val) if pd.notna(p_val) and str(p_val) != 'nan' else str(i_val) if pd.notna(i_val) and str(i_val) != 'nan' else ''
        is_ephemeral = row.get('is_ephemeral', False)
        
        log_id = row.get('log_id', '')
        scenario_id = row.get('scenario_id', None)
        
        start_alerts_len = len(alerts)
        
        # 1. Privileged pods without controller ownership
        if action == 'PodCreate':
            is_priv = row.get('is_privileged', row.get('privileged', False))
            if is_priv and pd.isna(controller):
                alerts.append({
                    'log_id': log_id,
                    'timestamp': t,
                    'principal': principal,
                    'namespace_account': row.get('namespace', row.get('account')),
                    'signal_type': 'PrivilegedPodNoController',
                    'severity': 0.9,
                    'justification': f"Privileged pod {resource} created without a managing controller."
                })

        # 2. Public IP on non-load-balancer resources (simulated with CreateBucket for cloud, Service for K8s)
        if action == 'CreateBucket':
            if isinstance(tags, dict) and str(tags.get('public')).lower() == 'true':
                alerts.append({
                    'log_id': log_id,
                    'timestamp': t,
                    'principal': principal,
                    'namespace_account': row.get('namespace', row.get('account')),
                    'signal_type': 'PublicExposure',
                    'severity': 0.85,
                    'justification': f"Bucket {resource} created with public access."
                })

        # 3. Burst creation rate (Z-score check)
        if action in ['RunInstances', 'PodCreate']:
            # Check if this timestamp falls in a burst minute
            # Round down to nearest minute to match resampling
            minute_floor = t.floor('Min')
            if not creation_events.empty and minute_floor in burst_times:
                # To reduce noise, only flag if it lacks proper CI/CD tags or has anomalies
                # (Legitimate bursts should be suppressed if they have clear CI tags, but the requirement says 'must suppress', so we lower severity or skip)
                if is_ephemeral and (isinstance(tags, dict) and 'owner' in tags):
                    pass # Suppress legitimate burst
                else:
                    alerts.append({
                        'log_id': log_id,
                        'timestamp': t,
                        'principal': principal,
                        'namespace_account': row.get('namespace', row.get('account')),
                        'signal_type': 'AnomalousBurst',
                        'severity': 0.8,
                        'justification': f"Resource {resource} created during an anomalous burst of activity."
                    })

        # 4. Missing tags/labels on ephemeral compute
        if action in ['RunInstances', 'PodCreate'] and is_ephemeral:
            if (isinstance(tags, dict) and len(tags) == 0) and (isinstance(labels, dict) and len(labels) == 0):
                alerts.append({
                    'log_id': log_id,
                    'timestamp': t,
                    'principal': principal,
                    'namespace_account': row.get('namespace', row.get('account')),
                    'signal_type': 'MissingEphemeralTags',
                    'severity': 0.6,
                    'justification': f"Ephemeral compute resource {resource} is missing ownership/TTL tags."
                })

        # 5. Off-hours or anomalous assumed-role activity
        if action == 'AssumeRole' and 'unknown' in principal.lower():
            alerts.append({
                'log_id': log_id,
                'timestamp': t,
                'principal': principal,
                'namespace_account': row.get('namespace', row.get('account')),
                'signal_type': 'AnomalousIdentitySession',
                'severity': 0.75,
                'justification': f"Unusual AssumeRole activity from {principal}."
            })
            
        if action == 'FederatedLogin' and row.get('location') == 'UnusualLocation':
            alerts.append({
                'log_id': log_id,
                'timestamp': t,
                'principal': principal,
                'namespace_account': row.get('namespace', row.get('account')),
                'signal_type': 'AnomalousIdentitySession',
                'severity': 0.75,
                'justification': f"Federated login from unusual location for {principal}."
            })
            
        if action == 'ConsoleLogin' and row.get('mfa_used', True) == False:
            alerts.append({
                'log_id': log_id,
                'timestamp': t,
                'principal': principal,
                'namespace_account': row.get('namespace', row.get('account')),
                'signal_type': 'AnomalousIdentitySession',
                'severity': 0.75,
                'justification': f"Console login without MFA from {row.get('source_ip', 'unknown IP')} for {principal}."
            })

        # 6. Data Exfiltration (Large PutObject)
        if action == 'PutObject':
            bytes_transferred = row.get('bytes_transferred', 0)
            if bytes_transferred > 1_000_000_000:
                alerts.append({
                    'log_id': log_id,
                    'timestamp': t,
                    'principal': principal,
                    'namespace_account': row.get('namespace', row.get('account')),
                    'signal_type': 'DataExfiltration',
                    'severity': 0.95,
                    'justification': f"Massive data transfer ({bytes_transferred} bytes) via PutObject to {resource}."
                })

        if len(alerts) > start_alerts_len and pd.notna(scenario_id):
            for i in range(start_alerts_len, len(alerts)):
                alerts[i]['scenario_id'] = scenario_id

    alerts_df = pd.DataFrame(alerts)
    return alerts_df

if __name__ == "__main__":
    from ingestion import ingest_all
    from ephemeral_classifier import classify_ephemeral
    df = ingest_all("../cloud_logs.json", "../k8s_logs.json", "../identity_logs.json")
    if not df.empty:
        df = classify_ephemeral(df)
        alerts_df = detect_risks(df)
        print(f"Detected {len(alerts_df)} risk signals.")
        if not alerts_df.empty:
            print(alerts_df['signal_type'].value_counts())
