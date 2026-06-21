import pandas as pd

def classify_ephemeral(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds 'is_ephemeral' and 'ephemeral_confidence' columns to the dataframe based on deterministic
    and statistical heuristics.
    """
    if df.empty:
        return df

    # Initialize default values
    df['is_ephemeral'] = False
    df['ephemeral_confidence'] = 0.0

    # Patterns indicating ephemeral compute
    ephemeral_keywords = ['tmp', 'temp', 'ci', 'job', 'runner', 'batch', 'worker']
    
    for idx, row in df.iterrows():
        confidence = 0.0
        resource_name = str(row.get('resource', '')).lower()
        action = str(row.get('action', ''))
        tags = row.get('tags') if pd.notna(row.get('tags')) else {}
        labels = row.get('labels') if pd.notna(row.get('labels')) else {}
        controller = row.get('controller_owner')
        
        # 1. K8s Controller heuristics
        if pd.notna(controller) and any(c in str(controller) for c in ['Job/', 'CronJob/']):
            confidence += 0.8
        
        # 2. Tag / Label heuristics
        all_metadata_keys = list(tags.keys()) + list(labels.keys()) if isinstance(tags, dict) and isinstance(labels, dict) else []
        all_metadata_values = list(tags.values()) + list(labels.values()) if isinstance(tags, dict) and isinstance(labels, dict) else []
        
        # Explicit TTL
        if any('ttl' in str(k).lower() for k in all_metadata_keys):
            confidence += 0.7
            
        # 3. Naming convention heuristics
        if any(kw in resource_name for kw in ephemeral_keywords):
            confidence += 0.4
            
        # 4. Specifically for Cloud Compute
        if action in ['RunInstances', 'PodCreate']:
            if isinstance(tags, dict) and 'owner' in tags and tags['owner'] in ['jenkins', 'gitlab', 'github']:
                confidence += 0.6
                
            # If it's an instance but no tags, could be an unmanaged ephemeral instance (hijacking)
            if isinstance(tags, dict) and len(tags) == 0 and action == 'RunInstances':
                confidence += 0.3 # Weak heuristic, could just be bad practice

        # Cap confidence at 1.0
        confidence = min(1.0, confidence)
        
        df.at[idx, 'ephemeral_confidence'] = confidence
        if confidence >= 0.5:
            df.at[idx, 'is_ephemeral'] = True

    return df

if __name__ == "__main__":
    # Simple test
    from ingestion import ingest_all
    df = ingest_all("../cloud_logs.json", "../k8s_logs.json", "../identity_logs.json")
    if not df.empty:
        classified_df = classify_ephemeral(df)
        ephemeral_count = classified_df['is_ephemeral'].sum()
        print(f"Classified {ephemeral_count} events as relating to ephemeral resources.")
