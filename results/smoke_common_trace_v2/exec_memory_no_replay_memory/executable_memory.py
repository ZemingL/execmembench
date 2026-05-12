"""Generated executable memory for the lifelong optimizer."""
ROUND = 4
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_c_mktsegment_custkey', 'idx_l_orderkey_shipdate', 'idx_o_custkey_orderdate']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.217987, 'idx_l_orderkey_shipdate': 2.885208, 'idx_o_custkey_orderdate': 1.409205}
REPLAY_MEMORY = [('q6_discount_revenue', [1346, 1711, 0.05, 0.06, 18]), ('q6_discount_revenue', [588, 953, 0.04, 0.08, 18]), ('q6_discount_revenue', [596, 961, 0.04, 0.1, 17]), ('q6_discount_revenue', [52, 417, 0.02, 0.06, 22]), ('q6_discount_revenue', [758, 1123, 0.05, 0.06, 14]), ('q6_discount_revenue', [452, 817, 0.02, 0.06, 32]), ('q6_discount_revenue', [240, 605, 0.02, 0.08, 29]), ('q6_discount_revenue', [886, 1251, 0.02, 0.08, 20]), ('q6_discount_revenue', [1271, 1636, 0.02, 0.08, 28]), ('q6_discount_revenue', [334, 699, 0.05, 0.1, 13]), ('q6_discount_revenue', [738, 1103, 0.02, 0.1, 20]), ('q6_discount_revenue', [722, 1087, 0.05, 0.06, 22]), ('q6_discount_revenue', [872, 1237, 0.02, 0.08, 21]), ('q6_discount_revenue', [1318, 1683, 0.02, 0.06, 23]), ('q6_discount_revenue', [950, 1315, 0.04, 0.1, 20]), ('q6_discount_revenue', [1510, 1875, 0.02, 0.1, 20]), ('q3_shipping_priority', ['FURNITURE', 966, 508]), ('q6_discount_revenue', [744, 1109, 0.04, 0.1, 27]), ('q6_discount_revenue', [730, 1095, 0.05, 0.06, 12]), ('q6_discount_revenue', [491, 856, 0.02, 0.1, 17]), ('q3_shipping_priority', ['HOUSEHOLD', 1443, 442]), ('q3_shipping_priority', ['MACHINERY', 1317, 1597]), ('q6_discount_revenue', [742, 1107, 0.02, 0.1, 22]), ('q6_discount_revenue', [266, 631, 0.05, 0.1, 31]), ('q6_discount_revenue', [170, 535, 0.05, 0.08, 22]), ('q6_discount_revenue', [1316, 1681, 0.02, 0.1, 27]), ('q6_discount_revenue', [396, 761, 0.02, 0.06, 17]), ('q3_shipping_priority', ['BUILDING', 1141, 1893]), ('q3_shipping_priority', ['HOUSEHOLD', 438, 1872]), ('q6_discount_revenue', [1412, 1777, 0.05, 0.08, 32]), ('q6_discount_revenue', [1593, 1958, 0.05, 0.06, 17]), ('q6_discount_revenue', [646, 1011, 0.02, 0.06, 32])]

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
