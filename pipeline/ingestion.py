import pandas as pd
import json

def load_json_to_df(file_path, source_name):
    try:
        with open(file_path, "r") as f:
            data = json.load(f)
        df = pd.DataFrame(data)
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df['event_source'] = source_name
        return df
    except FileNotFoundError:
        print(f"File {file_path} not found.")
        return pd.DataFrame()

def ingest_all(cloud_path, k8s_path, identity_path):
    cloud_df = load_json_to_df(cloud_path, "cloud")
    k8s_df = load_json_to_df(k8s_path, "k8s")
    identity_df = load_json_to_df(identity_path, "identity")
    
    # Combine all into a master event dataframe
    frames = [df for df in [cloud_df, k8s_df, identity_df] if not df.empty]
    
    if frames:
        unified_df = pd.concat(frames, ignore_index=True)
        unified_df = unified_df.sort_values(by="timestamp").reset_index(drop=True)
        return unified_df
    return pd.DataFrame()

if __name__ == "__main__":
    df = ingest_all("../cloud_logs.json", "../k8s_logs.json", "../identity_logs.json")
    print(f"Ingested {len(df)} total events.")
    print(df.head())
