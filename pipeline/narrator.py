import pandas as pd

def generate_narrative(incident: dict) -> str:
    """
    Generates a deterministic incident narrative with 4 explicit sections:
    """
    alerts = incident.get('alerts', [])
    if not alerts:
        return "No alerts in this incident."
    
    principals = incident.get('principals', [])
    namespaces = incident.get('namespaces', [])
    signal_types = incident.get('signal_types', [])
    severity = incident.get('severity', 'LOW')
    score = incident.get('risk_score', 0)
    
    prin_str = ", ".join(principals) if principals else "Unknown Identity"
    ns_str = ", ".join(namespaces) if namespaces else "Multiple Resources"
    
    # 1. Executive Summary
    if "AnomalousIdentitySession" in signal_types and "PrivilegedPodNoController" in signal_types and "AnomalousBurst" in signal_types:
        exfil_text = " and exfiltrated massive data volumes to a rogue S3 bucket" if "DataExfiltration" in signal_types else ""
        what_happened = f"""**CRITICAL MULTI-STAGE COMPROMISE DETECTED.**
- **Attacker Profile**: `{prin_str}`
- **Target Scope**: `{ns_str}`
- **Attack Sequence**: 1) Anomalous Console Login ➔ 2) Unauthorized Privilege Escalation ➔ 3) Massive Compute Burst{exfil_text}.
- **Impact**: High probability of resource hijacking, ephemeral crypto-mining, and financial drain."""
    elif "AnomalousBurst" in signal_types:
        what_happened = f"""**ANOMALOUS COMPUTE BURST DETECTED.**
- **Attacker Profile**: `{prin_str}`
- **Target Scope**: `{ns_str}`
- **Behavior**: Initiated a statistically massive resource burst, deviating violently from the 30-minute operational baseline."""
    elif "PrivilegedPodNoController" in signal_types:
        what_happened = f"""**UNAUTHORIZED PRIVILEGE ESCALATION.**
- **Attacker Profile**: `{prin_str}`
- **Behavior**: Deployed unmanaged, privileged workloads attempting to bypass standard Kubernetes Controller guardrails in `{ns_str}`."""
    else:
        what_happened = f"The system detected anomalous activity involving identity **{prin_str}** interacting with resources in **{ns_str}**."

    # 2. Detection Rationale & MITRE Mapping
    mitre_tags = []
    if "AnomalousBurst" in signal_types or "PrivilegedPodNoController" in signal_types:
        mitre_tags.append("T1496 (Resource Hijacking)")
        mitre_tags.append("T1578 (Modify Cloud Compute Infrastructure)")
    if "PublicExposure" in signal_types:
        mitre_tags.append("T1190 (Exploit Public-Facing Application)")
    if "DataExfiltration" in signal_types:
        mitre_tags.append("T1048 (Exfiltration Over Web Service)")
        
    mitre_str = f"**MITRE ATT&CK Mappings:** {', '.join(mitre_tags)}" if mitre_tags else "**MITRE ATT&CK Mappings:** None mapped"
    
    why_flagged = f"""- **Risk Score**: **{score}** (Severity: {severity})
- **Correlation**: Fused {len(alerts)} distinct alerts across {len(signal_types)} behavioral anomaly vectors ({', '.join(signal_types)}).
- {mitre_str}"""

    # 3. Correlated Evidence
    evidence_lines = []
    for a in alerts[:5]:  # Top 5 evidence points
        evidence_lines.append(f"- **{a.get('timestamp', '')}**: {a.get('signal_type', 'Alert')} - {a.get('justification', '')}")
    if len(alerts) > 5:
        evidence_lines.append(f"- ... and {len(alerts) - 5} additional correlated events appended to this incident.")
    evidence = "\n".join(evidence_lines)

    # 4. Recommended Remediation
    remediation = "- 1. Conduct a full audit of the associated identity credentials.\n- 2. Validate the authorization of the detected resource provisioning.\n- 3. Terminate active sessions immediately if the activity is unverified."
    if "AnomalousIdentitySession" in signal_types or "PrivilegedPodNoController" in signal_types:
        remediation = "- 1. **IMMEDIATE ACTION REQUIRED:** Revoke all active sessions and tokens for the implicated identity.\n- 2. Isolate and terminate any workloads provisioned by this identity during the incident window.\n- 3. Initiate credential rotation and review audit logs for lateral movement."

    narrative = f"### Executive Summary\n{what_happened}\n\n### Detection Rationale\n{why_flagged}\n\n### Correlated Evidence\n{evidence}\n\n### Recommended Remediation\n{remediation}"
    return narrative

def enrich_incidents_with_narratives(incidents_df: pd.DataFrame) -> pd.DataFrame:
    if incidents_df.empty:
        return incidents_df
        
    narratives = []
    for _, row in incidents_df.iterrows():
        narratives.append(generate_narrative(row.to_dict()))
        
    incidents_df['narrative'] = narratives
    return incidents_df
