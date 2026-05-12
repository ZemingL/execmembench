"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.222781, 'idx_l_orderkey_shipdate': 1.712559, 'idx_l_shipmode_receipt_commit': 3.331423, 'idx_l_suppkey_orderkey': 2.101007, 'idx_n_regionkey_nationkey': 0.815226, 'idx_o_custkey_orderdate': 2.574317, 'idx_o_orderdate_custkey': 5.654753}
REPLAY_MEMORY = [('q6_discount_revenue', [1156, 1521, 0.02, 0.1, 25]), ('q6_discount_revenue', [457, 822, 0.04, 0.1, 27]), ('q6_discount_revenue', [1301, 1666, 0.02, 0.06, 15]), ('q3_shipping_priority', ['BUILDING', 1008, 1178]), ('q6_discount_revenue', [1593, 1958, 0.04, 0.06, 12]), ('q3_shipping_priority', ['AUTOMOBILE', 1592, 472]), ('q6_discount_revenue', [669, 1034, 0.05, 0.08, 20]), ('q3_shipping_priority', ['FURNITURE', 795, 412]), ('q5_regional_revenue', ['AFRICA', 1100, 1465]), ('q6_discount_revenue', [1807, 2172, 0.04, 0.06, 25]), ('q3_shipping_priority', ['MACHINERY', 1256, 592]), ('q5_regional_revenue', ['AFRICA', 1155, 1520]), ('q6_discount_revenue', [41, 406, 0.02, 0.1, 25]), ('q3_shipping_priority', ['HOUSEHOLD', 864, 1344]), ('q5_regional_revenue', ['AMERICA', 496, 861]), ('q10_returned_customers', [59, 179]), ('q6_discount_revenue', [271, 636, 0.02, 0.08, 25]), ('q3_shipping_priority', ['MACHINERY', 1435, 1519]), ('q5_regional_revenue', ['MIDDLE EAST', 1273, 1638]), ('q10_returned_customers', [1829, 1949]), ('q6_discount_revenue', [351, 716, 0.02, 0.06, 30]), ('q3_shipping_priority', ['MACHINERY', 1209, 1412]), ('q5_regional_revenue', ['AMERICA', 661, 1026]), ('q10_returned_customers', [504, 624]), ('q12_shipmode_priority', ['TRUCK', 'AIR', 1093, 1458]), ('q6_discount_revenue', [1194, 1559, 0.05, 0.1, 22]), ('q3_shipping_priority', ['AUTOMOBILE', 778, 2145]), ('q5_regional_revenue', ['AMERICA', 1228, 1593]), ('q10_returned_customers', [668, 788]), ('q12_shipmode_priority', ['RAIL', 'TRUCK', 276, 641]), ('q6_discount_revenue', [1415, 1780, 0.05, 0.1, 23]), ('q3_shipping_priority', ['MACHINERY', 1139, 1869]), ('q5_regional_revenue', ['AFRICA', 584, 949]), ('q10_returned_customers', [63, 183]), ('q12_shipmode_priority', ['RAIL', 'AIR', 252, 617]), ('q14_promo_revenue', [109, 139]), ('q6_discount_revenue', [959, 1324, 0.05, 0.08, 30]), ('q3_shipping_priority', ['FURNITURE', 933, 1133]), ('q5_regional_revenue', ['MIDDLE EAST', 67, 432]), ('q10_returned_customers', [376, 496]), ('q12_shipmode_priority', ['TRUCK', 'AIR', 1222, 1587]), ('q14_promo_revenue', [493, 523])]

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
