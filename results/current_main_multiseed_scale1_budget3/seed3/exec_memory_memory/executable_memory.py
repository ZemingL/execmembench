"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.807167, 'idx_l_orderkey_shipdate': 0.880962, 'idx_l_shipmode_receipt_commit': 3.837844, 'idx_l_suppkey_orderkey': 0.916137, 'idx_n_regionkey_nationkey': 1.089663, 'idx_o_custkey_orderdate': 1.983971, 'idx_o_orderdate_custkey': 2.047719}
REPLAY_MEMORY = [('q6_discount_revenue', [1128, 1493, 0.02, 0.06, 20]), ('q6_discount_revenue', [1419, 1784, 0.04, 0.08, 20]), ('q6_discount_revenue', [1157, 1522, 0.04, 0.08, 14]), ('q3_shipping_priority', ['MACHINERY', 915, 1688]), ('q6_discount_revenue', [775, 1140, 0.05, 0.08, 13]), ('q3_shipping_priority', ['MACHINERY', 1206, 861]), ('q6_discount_revenue', [568, 933, 0.05, 0.06, 29]), ('q3_shipping_priority', ['HOUSEHOLD', 779, 2049]), ('q5_regional_revenue', ['AFRICA', 62, 427]), ('q6_discount_revenue', [188, 553, 0.05, 0.08, 24]), ('q3_shipping_priority', ['BUILDING', 815, 554]), ('q5_regional_revenue', ['MIDDLE EAST', 702, 1067]), ('q6_discount_revenue', [1001, 1366, 0.02, 0.08, 17]), ('q3_shipping_priority', ['FURNITURE', 1458, 1269]), ('q5_regional_revenue', ['EUROPE', 21, 386]), ('q10_returned_customers', [1903, 2023]), ('q6_discount_revenue', [709, 1074, 0.02, 0.1, 16]), ('q3_shipping_priority', ['FURNITURE', 870, 1799]), ('q5_regional_revenue', ['AFRICA', 1590, 1955]), ('q10_returned_customers', [519, 639]), ('q6_discount_revenue', [996, 1361, 0.02, 0.08, 25]), ('q3_shipping_priority', ['MACHINERY', 682, 843]), ('q5_regional_revenue', ['ASIA', 1819, 2184]), ('q10_returned_customers', [658, 778]), ('q12_shipmode_priority', ['RAIL', 'MAIL', 1576, 1941]), ('q6_discount_revenue', [359, 724, 0.02, 0.1, 16]), ('q3_shipping_priority', ['HOUSEHOLD', 1156, 1623]), ('q5_regional_revenue', ['EUROPE', 800, 1165]), ('q10_returned_customers', [1124, 1244]), ('q12_shipmode_priority', ['AIR', 'TRUCK', 234, 599]), ('q6_discount_revenue', [269, 634, 0.02, 0.06, 18]), ('q3_shipping_priority', ['MACHINERY', 700, 1747]), ('q5_regional_revenue', ['AFRICA', 749, 1114]), ('q10_returned_customers', [2033, 2153]), ('q12_shipmode_priority', ['AIR', 'AIR', 1230, 1595]), ('q14_promo_revenue', [101, 131]), ('q6_discount_revenue', [506, 871, 0.02, 0.1, 31]), ('q3_shipping_priority', ['AUTOMOBILE', 678, 1492]), ('q5_regional_revenue', ['AMERICA', 1577, 1942]), ('q10_returned_customers', [1388, 1508]), ('q12_shipmode_priority', ['MAIL', 'RAIL', 1568, 1933]), ('q14_promo_revenue', [1353, 1383])]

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
