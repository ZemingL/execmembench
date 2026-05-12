"""Generated MySQL executable memory."""
ROUND = 12
ACTIVE_INDEXES = ['idx_day_campaign', 'idx_tenant_day']
INDEX_SCORES = {'idx_day_campaign': 0.611919, 'idx_tenant_day': 0.508035}

def candidate_score(index_name, speedup, violation_gain, replay_latency):
    learned_bonus = 0.08 * INDEX_SCORES.get(index_name, 0.0)
    return speedup + 15.0 * violation_gain - 0.001 * replay_latency + learned_bonus

def eviction_harm(index_name, latency_delta, violation_delta, protected=False):
    return latency_delta + 50.0 * violation_delta + 0.05 * INDEX_SCORES.get(index_name, 0.0) + (1000.0 if protected else 0.0)

