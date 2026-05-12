"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 3.051675, 'idx_l_orderkey_shipdate': 0.916131, 'idx_l_shipmode_receipt_commit': 4.02489, 'idx_l_suppkey_orderkey': 0.730287, 'idx_n_regionkey_nationkey': 1.264377, 'idx_o_custkey_orderdate': 3.266223, 'idx_o_orderdate_custkey': 4.476061, 'idx_s_nationkey_suppkey': 1.361484}
REPLAY_MEMORY = [('q6_discount_revenue', [1331, 1696, 0.02, 0.1, 24]), ('q6_discount_revenue', [1042, 1407, 0.02, 0.1, 16]), ('q6_discount_revenue', [1322, 1687, 0.04, 0.06, 31]), ('q3_shipping_priority', ['FURNITURE', 770, 1668]), ('q6_discount_revenue', [643, 1008, 0.04, 0.1, 21]), ('q3_shipping_priority', ['BUILDING', 977, 1747]), ('q6_discount_revenue', [69, 434, 0.04, 0.1, 31]), ('q3_shipping_priority', ['AUTOMOBILE', 667, 552]), ('q5_regional_revenue', ['AFRICA', 70, 435]), ('q6_discount_revenue', [96, 461, 0.04, 0.06, 19]), ('q3_shipping_priority', ['BUILDING', 1368, 1999]), ('q5_regional_revenue', ['MIDDLE EAST', 944, 1309]), ('q6_discount_revenue', [1802, 2167, 0.05, 0.08, 27]), ('q3_shipping_priority', ['BUILDING', 501, 1270]), ('q5_regional_revenue', ['MIDDLE EAST', 935, 1300]), ('q10_returned_customers', [476, 596]), ('q6_discount_revenue', [1730, 2095, 0.02, 0.08, 17]), ('q3_shipping_priority', ['AUTOMOBILE', 677, 562]), ('q5_regional_revenue', ['AMERICA', 1371, 1736]), ('q10_returned_customers', [759, 879]), ('q6_discount_revenue', [1552, 1917, 0.02, 0.08, 17]), ('q3_shipping_priority', ['AUTOMOBILE', 1512, 1137]), ('q5_regional_revenue', ['AMERICA', 1224, 1589]), ('q10_returned_customers', [1576, 1696]), ('q12_shipmode_priority', ['AIR', 'TRUCK', 1133, 1498]), ('q6_discount_revenue', [1239, 1604, 0.04, 0.1, 28]), ('q3_shipping_priority', ['HOUSEHOLD', 1159, 622]), ('q5_regional_revenue', ['AFRICA', 1814, 2179]), ('q10_returned_customers', [45, 165]), ('q12_shipmode_priority', ['SHIP', 'AIR', 1194, 1559]), ('q6_discount_revenue', [1127, 1492, 0.04, 0.08, 31]), ('q3_shipping_priority', ['MACHINERY', 686, 865]), ('q5_regional_revenue', ['AFRICA', 1754, 2119]), ('q10_returned_customers', [179, 299]), ('q12_shipmode_priority', ['AIR', 'SHIP', 124, 489]), ('q14_promo_revenue', [962, 992]), ('q6_discount_revenue', [1031, 1396, 0.02, 0.1, 20]), ('q3_shipping_priority', ['AUTOMOBILE', 1205, 2045]), ('q5_regional_revenue', ['AMERICA', 1642, 2007]), ('q10_returned_customers', [14, 134]), ('q12_shipmode_priority', ['MAIL', 'TRUCK', 78, 443]), ('q14_promo_revenue', [390, 420])]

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
