"""Generated executable memory for the lifelong optimizer."""
ROUND = 3
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipdate_discount_quantity', 'idx_o_custkey_orderdate']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.708642, 'idx_l_orderkey_shipdate': 0.887436, 'idx_l_shipdate_discount_quantity': 1.432029, 'idx_o_custkey_orderdate': 0.688047, 'idx_o_orderdate_custkey': 0.916932}
REPLAY_MEMORY = [('q6_discount_revenue', [1675, 2040, 0.04, 0.06, 25]), ('q6_discount_revenue', [61, 426, 0.04, 0.06, 28]), ('q6_discount_revenue', [62, 427, 0.02, 0.08, 20]), ('q6_discount_revenue', [776, 1141, 0.04, 0.1, 25]), ('q6_discount_revenue', [1748, 2113, 0.05, 0.06, 17]), ('q6_discount_revenue', [70, 435, 0.05, 0.06, 20]), ('q6_discount_revenue', [1646, 2011, 0.05, 0.06, 24]), ('q6_discount_revenue', [402, 767, 0.04, 0.1, 27]), ('q6_discount_revenue', [1567, 1932, 0.04, 0.1, 17]), ('q6_discount_revenue', [878, 1243, 0.05, 0.1, 20]), ('q6_discount_revenue', [1207, 1572, 0.02, 0.1, 31]), ('q6_discount_revenue', [873, 1238, 0.05, 0.06, 17]), ('q3_shipping_priority', ['FURNITURE', 484, 1649]), ('q3_shipping_priority', ['HOUSEHOLD', 566, 440]), ('q6_discount_revenue', [1687, 2052, 0.04, 0.08, 27]), ('q3_shipping_priority', ['FURNITURE', 1111, 1832]), ('q6_discount_revenue', [282, 647, 0.04, 0.08, 27]), ('q3_shipping_priority', ['HOUSEHOLD', 1488, 1232]), ('q6_discount_revenue', [722, 1087, 0.04, 0.06, 16]), ('q3_shipping_priority', ['MACHINERY', 559, 1895]), ('q3_shipping_priority', ['AUTOMOBILE', 612, 1072]), ('q6_discount_revenue', [9, 374, 0.04, 0.06, 15])]

def should_keep_index(index_name):
    return index_name in ACTIVE_INDEXES

def candidate_score(index_name, speedup, violation_gain, replay_latency):
    keep_bonus = 0.25 if should_keep_index(index_name) else 0.0
    learned_bonus = 0.08 * INDEX_SCORES.get(index_name, 0.0)
    return speedup + 15.0 * violation_gain - 0.001 * replay_latency + keep_bonus + learned_bonus

def eviction_harm(index_name, latency_delta, violation_delta, protected=False):
    protected_penalty = 1000.0 if protected else 0.0
    learned_penalty = 0.05 * INDEX_SCORES.get(index_name, 0.0)
    return latency_delta + 50.0 * violation_delta + learned_penalty + protected_penalty

def replay_count():
    return len(REPLAY_MEMORY)
