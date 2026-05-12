"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 1.492995, 'idx_l_orderkey_shipdate': 2.306664, 'idx_l_shipmode_receipt_commit': 3.648971, 'idx_l_suppkey_orderkey': 1.792661, 'idx_n_regionkey_nationkey': 0.787818, 'idx_o_custkey_orderdate': 2.597515, 'idx_o_orderdate_custkey': 5.328563}
REPLAY_MEMORY = [('q6_discount_revenue', [946, 1311, 0.02, 0.1, 24]), ('q6_discount_revenue', [387, 752, 0.02, 0.06, 18]), ('q6_discount_revenue', [1650, 2015, 0.04, 0.08, 29]), ('q3_shipping_priority', ['HOUSEHOLD', 1299, 858]), ('q6_discount_revenue', [53, 418, 0.04, 0.06, 23]), ('q3_shipping_priority', ['FURNITURE', 603, 1871]), ('q6_discount_revenue', [406, 771, 0.04, 0.06, 16]), ('q3_shipping_priority', ['BUILDING', 412, 2043]), ('q5_regional_revenue', ['EUROPE', 814, 1179]), ('q6_discount_revenue', [158, 523, 0.05, 0.1, 29]), ('q3_shipping_priority', ['AUTOMOBILE', 1131, 969]), ('q5_regional_revenue', ['ASIA', 1171, 1536]), ('q6_discount_revenue', [650, 1015, 0.05, 0.06, 30]), ('q3_shipping_priority', ['FURNITURE', 739, 651]), ('q5_regional_revenue', ['EUROPE', 117, 482]), ('q10_returned_customers', [43, 163]), ('q6_discount_revenue', [701, 1066, 0.04, 0.08, 14]), ('q3_shipping_priority', ['BUILDING', 1100, 1166]), ('q5_regional_revenue', ['MIDDLE EAST', 1671, 2036]), ('q10_returned_customers', [1572, 1692]), ('q6_discount_revenue', [378, 743, 0.05, 0.08, 23]), ('q3_shipping_priority', ['FURNITURE', 513, 1312]), ('q5_regional_revenue', ['AMERICA', 1037, 1402]), ('q10_returned_customers', [308, 428]), ('q12_shipmode_priority', ['AIR', 'SHIP', 1165, 1530]), ('q6_discount_revenue', [1006, 1371, 0.05, 0.06, 23]), ('q3_shipping_priority', ['HOUSEHOLD', 977, 1118]), ('q5_regional_revenue', ['ASIA', 740, 1105]), ('q10_returned_customers', [775, 895]), ('q12_shipmode_priority', ['TRUCK', 'AIR', 1031, 1396]), ('q6_discount_revenue', [1414, 1779, 0.02, 0.1, 28]), ('q3_shipping_priority', ['MACHINERY', 1509, 622]), ('q5_regional_revenue', ['AMERICA', 1374, 1739]), ('q10_returned_customers', [1960, 2080]), ('q12_shipmode_priority', ['AIR', 'AIR', 2, 367]), ('q14_promo_revenue', [443, 473]), ('q6_discount_revenue', [1463, 1828, 0.04, 0.06, 21]), ('q3_shipping_priority', ['HOUSEHOLD', 1567, 878]), ('q5_regional_revenue', ['AMERICA', 343, 708]), ('q10_returned_customers', [168, 288]), ('q12_shipmode_priority', ['SHIP', 'AIR', 1670, 2035]), ('q14_promo_revenue', [1270, 1300])]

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
