import json
from datetime import datetime

def generate_decision_ledger(incident: dict) -> list:
    """
    Generates a structured decision ledger for explainability and audit readiness.
    For every incident store: incident_id, signal, weight, threshold, contribution, final_score, timestamp
    """
    alerts = incident.get('alerts', [])
    if not alerts:
        return []
        
    incident_id = incident.get('incident_id', 'UNKNOWN')
    final_score = incident.get('risk_score', 0.0)
    ts = datetime.utcnow().isoformat()
    
    ledger = []
    
    # Extract signals and mock weights based on severity
    for a in alerts:
        signal_type = a.get('signal_type', 'Unknown')
        severity = a.get('severity', 0)
        
        # Determine weight and threshold based on severity
        weight = severity * 10
        threshold = 5.0
        contribution = weight * 1.5 if severity >= 8 else weight * 1.0
        
        entry = {
            "incident_id": incident_id,
            "signal": signal_type,
            "weight": round(weight, 1),
            "threshold": threshold,
            "contribution": round(contribution, 1),
            "final_score": final_score,
            "timestamp": ts
        }
        
        # Deduplicate signals for the ledger to avoid noise
        if not any(x['signal'] == signal_type for x in ledger):
            ledger.append(entry)
            
    # Add multipliers as their own ledger entries for full explainability
    signal_types_count = len(incident.get('signal_types', []))
    if signal_types_count > 1:
        ledger.append({
            "incident_id": incident_id,
            "signal": "DiversityMultiplier",
            "weight": (signal_types_count - 1) * 0.1,
            "threshold": 0.0,
            "contribution": f"x{1.0 + ((signal_types_count - 1) * 0.1):.2f}",
            "final_score": final_score,
            "timestamp": ts
        })
        
    volume = len(alerts)
    if volume > 1:
        ledger.append({
            "incident_id": incident_id,
            "signal": "VolumeMultiplier",
            "weight": volume * 0.05,
            "threshold": 0.0,
            "contribution": f"x{min(1.5, 1.0 + (volume * 0.05)):.2f}",
            "final_score": final_score,
            "timestamp": ts
        })
        
    return ledger
