import pandas as pd
from datetime import timedelta
import uuid
import networkx as nx

def correlate_alerts(alerts_df: pd.DataFrame, window_minutes=20) -> pd.DataFrame:
    """
    Clusters Layer 2 alerts into Layer 3 incidents based on time window and graph relationships.
    Uses NetworkX to build a relationship graph (resource <-> identity <-> namespace).
    """
    if alerts_df.empty:
        return pd.DataFrame()

    # Sort alerts by timestamp
    alerts_df = alerts_df.sort_values(by='timestamp').reset_index(drop=True)
    
    incidents = []
    
    for idx, alert in alerts_df.iterrows():
        alert_dict = alert.to_dict()
        t = alert['timestamp']
        
        # Extract entities for graph linking, strictly filtering out nulls/nans so they don't form 'gravity wells' in the graph
        entities = []
        principal = alert.get('principal')
        if pd.notna(principal) and str(principal).strip() not in ['', 'nan', 'None', 'Unknown']: 
            entities.append(('principal', str(principal)))
        
        ns = alert.get('namespace_account')
        if pd.notna(ns) and str(ns).strip() not in ['', 'nan', 'None', 'Unknown']: 
            entities.append(('namespace', str(ns)))
        
        # Assuming resource might be in the original df but let's grab it if it exists
        # In detection engine we don't currently pass the raw resource to the alert directly unless we added it
        # Actually, let's just use what we have in alerts (principal, namespace_account). 
        # Wait, detection engine DOES pass log_id. Let's just use principal and namespace_account for the graph
        # to ensure it works with current alert schema, but we can structure the graph logic robustly.
        
        matched_incident = None
        
        # Check active incidents within the sliding time window
        for inc in incidents:
            time_diff = abs((t - inc['end_time']).total_seconds()) / 60.0
            
            if time_diff <= window_minutes:
                # Graph Linking check: Does this alert share ANY entity node with the incident's graph?
                graph = inc['graph']
                shares_node = False
                for node_type, node_val in entities:
                    if graph.has_node(node_val):
                        shares_node = True
                        break
                
                if shares_node:
                    matched_incident = inc
                    break
        
        if matched_incident:
            # Add to existing incident
            matched_incident['alerts'].append(alert_dict)
            matched_incident['end_time'] = max(matched_incident['end_time'], t)
            matched_incident['signal_types'].add(alert['signal_type'])
            
            # Update the graph
            graph = matched_incident['graph']
            if entities:
                # Connect all entities from this alert together in the incident graph
                first_node = entities[0][1]
                graph.add_node(first_node, type=entities[0][0])
                for node_type, node_val in entities[1:]:
                    graph.add_node(node_val, type=node_type)
                    graph.add_edge(first_node, node_val)
                    
        else:
            # Create new incident
            new_graph = nx.Graph()
            if entities:
                first_node = entities[0][1]
                new_graph.add_node(first_node, type=entities[0][0])
                for node_type, node_val in entities[1:]:
                    new_graph.add_node(node_val, type=node_type)
                    new_graph.add_edge(first_node, node_val)

            new_inc = {
                'incident_id': f"INC-{uuid.uuid4().hex[:8]}",
                'start_time': t,
                'end_time': t,
                'graph': new_graph,
                'signal_types': set([alert['signal_type']]),
                'alerts': [alert_dict]
            }
            incidents.append(new_inc)

    # Format output for downstream processing
    for inc in incidents:
        # Extract distinct entities from the graph
        principals = [n for n, d in inc['graph'].nodes(data=True) if d.get('type') == 'principal']
        namespaces = [n for n, d in inc['graph'].nodes(data=True) if d.get('type') == 'namespace']
        
        inc['principals'] = principals
        inc['namespaces'] = namespaces
        inc['signal_types'] = list(inc['signal_types'])
        inc['alert_count'] = len(inc['alerts'])
        
        # We don't need to persist the nx.Graph object in the final dataframe (can cause serialization issues)
        del inc['graph']

    return pd.DataFrame(incidents)
