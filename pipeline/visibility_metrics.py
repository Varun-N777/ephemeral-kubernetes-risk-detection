def compute_visibility(identified_count: int, ground_truth_count: int) -> dict:
    """
    Computes visibility metrics for ephemeral assets.
    visibility = identified_ephemeral / ground_truth_ephemeral
    """
    if ground_truth_count == 0:
        visibility = 100.0 if identified_count > 0 else 0.0
    else:
        visibility = min(100.0, (identified_count / ground_truth_count) * 100)
        
    return {
        "detected": identified_count,
        "missed": max(0, ground_truth_count - identified_count),
        "visibility_percentage": round(visibility, 1)
    }
