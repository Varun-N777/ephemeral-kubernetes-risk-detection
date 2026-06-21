def compute_correlation_quality(incidents: list) -> dict:
    """
    Evaluates incident correlation accuracy based on scenario tracking.
    
    False Merge: Unrelated alerts clustered.
    Split Incident: Same scenario split across incidents.
    """
    total_alerts = 0
    correlated_incidents = len(incidents)
    false_merges = 0
    split_incidents = 0
    
    scenario_to_incident = {}
    
    for inc in incidents:
        alerts = inc.get('alerts', [])
        total_alerts += len(alerts)
        
        scenarios_in_incident = set()
        for a in alerts:
            # Assumes alerts pass through the scenario_id from the original event
            sid = a.get('scenario_id')
            if sid:
                scenarios_in_incident.add(sid)
                
        # If an incident contains alerts from multiple distinct scenarios, it's a false merge
        if len(scenarios_in_incident) > 1:
            false_merges += 1
            
        for sid in scenarios_in_incident:
            if sid not in scenario_to_incident:
                scenario_to_incident[sid] = set()
            scenario_to_incident[sid].add(inc.get('incident_id'))
            
    # If a single scenario generated multiple distinct incidents, it's a split incident
    for sid, incident_ids in scenario_to_incident.items():
        if len(incident_ids) > 1:
            split_incidents += 1
            
    # Accuracy heuristic: perfect if 0 false merges and 0 splits
    total_scenarios = len(scenario_to_incident)
    if total_scenarios == 0:
        accuracy = 100.0
    else:
        # Subtract 10% per error type
        penalty = ((false_merges + split_incidents) / total_scenarios) * 10
        accuracy = max(0.0, 100.0 - penalty)
        
    return {
        "total_alerts": total_alerts,
        "correlated_incidents": correlated_incidents,
        "false_merges": false_merges,
        "split_incidents": split_incidents,
        "correlation_accuracy": round(accuracy, 1)
    }
