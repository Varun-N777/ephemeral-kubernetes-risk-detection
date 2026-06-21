import numpy as np

def compute_ttl_analytics(ttls: list) -> dict:
    """
    Computes advanced TTL intelligence metrics based on observed lifespans.
    """
    if not ttls:
        return {
            "median_lifetime": 0,
            "p95_lifetime": 0,
            "expired_asset_count": 0,
            "distribution": {"0-5m": 0, "5-15m": 0, "15-60m": 0, "1-6h": 0, "6h+": 0}
        }
        
    median = round(float(np.median(ttls)), 1)
    p95 = round(float(np.percentile(ttls, 95)), 1)
    
    dist = {"0-5m": 0, "5-15m": 0, "15-60m": 0, "1-6h": 0, "6h+": 0}
    for t in ttls:
        if t <= 300:
            dist["0-5m"] += 1
        elif t <= 900:
            dist["5-15m"] += 1
        elif t <= 3600:
            dist["15-60m"] += 1
        elif t <= 21600:
            dist["1-6h"] += 1
        else:
            dist["6h+"] += 1
            
    return {
        "median_lifetime": median,
        "p95_lifetime": p95,
        "expired_asset_count": len(ttls),
        "distribution": dist
    }
