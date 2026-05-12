"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.189771, 'idx_l_orderkey_shipdate': 0.590715, 'idx_l_shipmode_receipt_commit': 3.93369, 'idx_n_regionkey_nationkey': 1.145946, 'idx_o_custkey_orderdate': 2.673389, 'idx_o_orderdate_custkey': 5.705183, 'idx_s_nationkey_suppkey': 1.880049}
REPLAY_MEMORY = [('q6_discount_revenue', [129, 494, 0.04, 0.06, 16]), ('q6_discount_revenue', [54, 419, 0.05, 0.08, 28]), ('q6_discount_revenue', [1665, 2030, 0.04, 0.06, 31]), ('q3_shipping_priority', ['FURNITURE', 1546, 1936]), ('q6_discount_revenue', [1133, 1498, 0.05, 0.08, 15]), ('q3_shipping_priority', ['HOUSEHOLD', 946, 1278]), ('q6_discount_revenue', [707, 1072, 0.05, 0.08, 24]), ('q3_shipping_priority', ['AUTOMOBILE', 1012, 1349]), ('q5_regional_revenue', ['ASIA', 1099, 1464]), ('q6_discount_revenue', [1066, 1431, 0.02, 0.08, 24]), ('q3_shipping_priority', ['MACHINERY', 1494, 1342]), ('q5_regional_revenue', ['AMERICA', 867, 1232]), ('q6_discount_revenue', [1224, 1589, 0.04, 0.08, 30]), ('q3_shipping_priority', ['AUTOMOBILE', 1681, 844]), ('q5_regional_revenue', ['MIDDLE EAST', 1505, 1870]), ('q10_returned_customers', [1739, 1859]), ('q6_discount_revenue', [1304, 1669, 0.02, 0.1, 14]), ('q3_shipping_priority', ['MACHINERY', 456, 1384]), ('q5_regional_revenue', ['AFRICA', 1363, 1728]), ('q10_returned_customers', [1399, 1519]), ('q6_discount_revenue', [142, 507, 0.05, 0.06, 27]), ('q3_shipping_priority', ['BUILDING', 1384, 1320]), ('q5_regional_revenue', ['AFRICA', 977, 1342]), ('q10_returned_customers', [65, 185]), ('q12_shipmode_priority', ['TRUCK', 'TRUCK', 903, 1268]), ('q6_discount_revenue', [293, 658, 0.05, 0.06, 27]), ('q3_shipping_priority', ['MACHINERY', 776, 1300]), ('q5_regional_revenue', ['AFRICA', 308, 673]), ('q10_returned_customers', [1991, 2111]), ('q12_shipmode_priority', ['TRUCK', 'SHIP', 1825, 2190]), ('q6_discount_revenue', [1633, 1998, 0.02, 0.1, 28]), ('q3_shipping_priority', ['AUTOMOBILE', 1096, 1647]), ('q5_regional_revenue', ['AFRICA', 699, 1064]), ('q10_returned_customers', [252, 372]), ('q12_shipmode_priority', ['MAIL', 'MAIL', 1467, 1832]), ('q14_promo_revenue', [1858, 1888]), ('q6_discount_revenue', [794, 1159, 0.05, 0.1, 21]), ('q3_shipping_priority', ['MACHINERY', 1285, 1293]), ('q5_regional_revenue', ['AFRICA', 455, 820]), ('q10_returned_customers', [1843, 1963]), ('q12_shipmode_priority', ['AIR', 'AIR', 1823, 2188]), ('q14_promo_revenue', [1557, 1587])]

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
