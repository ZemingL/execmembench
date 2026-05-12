"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 1.312239, 'idx_l_orderkey_shipdate': 1.995357, 'idx_l_shipmode_receipt_commit': 2.666898, 'idx_l_suppkey_orderkey': 0.780108, 'idx_n_regionkey_nationkey': 1.997748, 'idx_o_custkey_orderdate': 2.518454, 'idx_o_orderdate_custkey': 5.849284}
REPLAY_MEMORY = [('q6_discount_revenue', [839, 1204, 0.05, 0.08, 22]), ('q6_discount_revenue', [605, 970, 0.02, 0.08, 32]), ('q6_discount_revenue', [395, 760, 0.05, 0.06, 21]), ('q3_shipping_priority', ['AUTOMOBILE', 1632, 1985]), ('q6_discount_revenue', [1092, 1457, 0.04, 0.1, 27]), ('q3_shipping_priority', ['FURNITURE', 1457, 1078]), ('q6_discount_revenue', [197, 562, 0.04, 0.1, 13]), ('q3_shipping_priority', ['MACHINERY', 1267, 1390]), ('q5_regional_revenue', ['AFRICA', 608, 973]), ('q6_discount_revenue', [1476, 1841, 0.05, 0.06, 18]), ('q3_shipping_priority', ['HOUSEHOLD', 1161, 1815]), ('q5_regional_revenue', ['MIDDLE EAST', 1623, 1988]), ('q6_discount_revenue', [1579, 1944, 0.05, 0.08, 24]), ('q3_shipping_priority', ['FURNITURE', 1548, 627]), ('q5_regional_revenue', ['MIDDLE EAST', 1236, 1601]), ('q10_returned_customers', [643, 763]), ('q6_discount_revenue', [1153, 1518, 0.04, 0.1, 24]), ('q3_shipping_priority', ['AUTOMOBILE', 1485, 820]), ('q5_regional_revenue', ['ASIA', 838, 1203]), ('q10_returned_customers', [1116, 1236]), ('q6_discount_revenue', [428, 793, 0.02, 0.1, 30]), ('q3_shipping_priority', ['HOUSEHOLD', 524, 2174]), ('q5_regional_revenue', ['EUROPE', 218, 583]), ('q10_returned_customers', [1821, 1941]), ('q12_shipmode_priority', ['AIR', 'AIR', 1698, 2063]), ('q6_discount_revenue', [209, 574, 0.04, 0.1, 20]), ('q3_shipping_priority', ['MACHINERY', 487, 1195]), ('q5_regional_revenue', ['AMERICA', 1351, 1716]), ('q10_returned_customers', [1538, 1658]), ('q12_shipmode_priority', ['AIR', 'AIR', 1385, 1750]), ('q6_discount_revenue', [881, 1246, 0.02, 0.1, 21]), ('q3_shipping_priority', ['FURNITURE', 1224, 890]), ('q5_regional_revenue', ['EUROPE', 1454, 1819]), ('q10_returned_customers', [1841, 1961]), ('q12_shipmode_priority', ['TRUCK', 'RAIL', 1514, 1879]), ('q14_promo_revenue', [519, 549]), ('q6_discount_revenue', [1167, 1532, 0.02, 0.08, 12]), ('q3_shipping_priority', ['HOUSEHOLD', 950, 1630]), ('q5_regional_revenue', ['EUROPE', 1319, 1684]), ('q10_returned_customers', [1361, 1481]), ('q12_shipmode_priority', ['SHIP', 'TRUCK', 574, 939]), ('q14_promo_revenue', [1073, 1103])]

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
