"""Generated MySQL executable memory."""
ROUND = 12
ACTIVE_INDEXES = ['idx_device_day', 'idx_product_day_quantity', 'idx_status_day_amount']
INDEX_SCORES = {'idx_campaign_day': 17.353927, 'idx_device_day': 14.369647, 'idx_product_day_quantity': 16.311055, 'idx_region_status_day': 11.692324, 'idx_status_day_amount': 5.627613, 'idx_tenant_day': 13.863162}

def candidate_score(index_name, speedup, violation_gain, replay_latency):
    learned_bonus = 0.08 * INDEX_SCORES.get(index_name, 0.0)
    return speedup + 15.0 * violation_gain - 0.001 * replay_latency + learned_bonus

def eviction_harm(index_name, latency_delta, violation_delta, protected=False):
    return latency_delta + 50.0 * violation_delta + 0.05 * INDEX_SCORES.get(index_name, 0.0) + (1000.0 if protected else 0.0)

