"""Generated MySQL executable memory."""
ROUND = 8
ACTIVE_INDEXES = ['idx_campaign_day', 'idx_region_status_day', 'idx_tenant_day']
INDEX_SCORES = {'idx_campaign_day': 0.859595, 'idx_day_tenant': 0.00324, 'idx_product_day_quantity': 0.206884, 'idx_region_status_day': 0.817727, 'idx_tenant_day': 0.734458}

def candidate_score(index_name, speedup, violation_gain, replay_latency):
    learned_bonus = 0.08 * INDEX_SCORES.get(index_name, 0.0)
    return speedup + 15.0 * violation_gain - 0.001 * replay_latency + learned_bonus

def eviction_harm(index_name, latency_delta, violation_delta, protected=False):
    return latency_delta + 50.0 * violation_delta + 0.05 * INDEX_SCORES.get(index_name, 0.0) + (1000.0 if protected else 0.0)

