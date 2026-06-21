import pandas as pd

def score_incidents(incidents_df: pd.DataFrame) -> pd.DataFrame:
    """
    Computes an Incident Risk Score (0-100) based on severity weights, number of alerts, and spread.
    """
    if incidents_df.empty:
        return incidents_df

    for idx, row in incidents_df.iterrows():
        alerts = row['alerts']
        
        # Base score is the max severity of its alerts * 100
        max_severity = max([a['severity'] for a in alerts]) if alerts else 0
        base_score = max_severity * 100
        
        # Multiplier for multiple distinct signal types (indicates complex attack)
        signal_types_count = len(row['signal_types'])
        diversity_multiplier = 1.0 + (0.1 * (signal_types_count - 1))
        
        # Multiplier for multiple alerts (volume)
        volume_multiplier = min(1.5, 1.0 + (len(alerts) * 0.05))
        
        final_score = base_score * diversity_multiplier * volume_multiplier
        
        # Cap at 100
        final_score = min(100.0, final_score)
        
        breakdown = f"Why this incident scored {round(final_score, 1)}\n"
        breakdown += f"Base Score (Severity)   {base_score}\n"
        if diversity_multiplier > 1.0:
            breakdown += f"Signal Diversity        x{diversity_multiplier:.2f}\n"
        if volume_multiplier > 1.0:
            breakdown += f"Alert Volume            x{volume_multiplier:.2f}\n"
        breakdown += "-" * 31 + "\n"
        breakdown += f"Final Score             {round(final_score, 1)}"
        
        incidents_df.at[idx, 'risk_score'] = round(final_score, 1)
        incidents_df.at[idx, 'score_breakdown'] = breakdown
        
        # Determine Severity Label
        if final_score >= 85:
            incidents_df.at[idx, 'severity'] = 'CRITICAL'
        elif final_score >= 65:
            incidents_df.at[idx, 'severity'] = 'HIGH'
        elif final_score >= 40:
            incidents_df.at[idx, 'severity'] = 'MEDIUM'
        else:
            incidents_df.at[idx, 'severity'] = 'LOW'

    # Sort by risk score descending
    incidents_df = incidents_df.sort_values(by='risk_score', ascending=False).reset_index(drop=True)
    return incidents_df
