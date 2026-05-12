"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.36178, 'idx_l_orderkey_shipdate': 1.174353, 'idx_l_shipmode_receipt_commit': 2.771165, 'idx_l_suppkey_orderkey': 0.684093, 'idx_n_regionkey_nationkey': 1.219981, 'idx_o_custkey_orderdate': 2.608727, 'idx_o_orderdate_custkey': 4.521545}
REPLAY_MEMORY = [('q6_discount_revenue', [54, 419, 0.02, 0.08, 12]), ('q6_discount_revenue', [92, 457, 0.04, 0.06, 14]), ('q6_discount_revenue', [1064, 1429, 0.02, 0.08, 20]), ('q3_shipping_priority', ['HOUSEHOLD', 950, 1558]), ('q6_discount_revenue', [304, 669, 0.04, 0.08, 19]), ('q3_shipping_priority', ['BUILDING', 1119, 1425]), ('q6_discount_revenue', [395, 760, 0.05, 0.1, 30]), ('q3_shipping_priority', ['BUILDING', 403, 2004]), ('q5_regional_revenue', ['AFRICA', 944, 1309]), ('q6_discount_revenue', [801, 1166, 0.02, 0.06, 16]), ('q3_shipping_priority', ['MACHINERY', 502, 833]), ('q5_regional_revenue', ['EUROPE', 1403, 1768]), ('q6_discount_revenue', [1120, 1485, 0.04, 0.08, 32]), ('q3_shipping_priority', ['FURNITURE', 1372, 714]), ('q5_regional_revenue', ['MIDDLE EAST', 1259, 1624]), ('q10_returned_customers', [1631, 1751]), ('q6_discount_revenue', [1063, 1428, 0.04, 0.06, 28]), ('q3_shipping_priority', ['BUILDING', 1372, 819]), ('q5_regional_revenue', ['ASIA', 311, 676]), ('q10_returned_customers', [570, 690]), ('q6_discount_revenue', [905, 1270, 0.04, 0.08, 19]), ('q3_shipping_priority', ['FURNITURE', 874, 676]), ('q5_regional_revenue', ['AFRICA', 41, 406]), ('q10_returned_customers', [893, 1013]), ('q12_shipmode_priority', ['AIR', 'TRUCK', 567, 932]), ('q6_discount_revenue', [1042, 1407, 0.04, 0.08, 24]), ('q3_shipping_priority', ['AUTOMOBILE', 502, 2164]), ('q5_regional_revenue', ['MIDDLE EAST', 1223, 1588]), ('q10_returned_customers', [1427, 1547]), ('q12_shipmode_priority', ['TRUCK', 'RAIL', 1399, 1764]), ('q6_discount_revenue', [166, 531, 0.02, 0.08, 21]), ('q3_shipping_priority', ['FURNITURE', 1003, 719]), ('q5_regional_revenue', ['AMERICA', 321, 686]), ('q10_returned_customers', [870, 990]), ('q12_shipmode_priority', ['TRUCK', 'RAIL', 224, 589]), ('q14_promo_revenue', [879, 909]), ('q6_discount_revenue', [1446, 1811, 0.02, 0.08, 29]), ('q3_shipping_priority', ['FURNITURE', 1429, 1188]), ('q5_regional_revenue', ['ASIA', 830, 1195]), ('q10_returned_customers', [948, 1068]), ('q12_shipmode_priority', ['AIR', 'AIR', 871, 1236]), ('q14_promo_revenue', [2016, 2046])]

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
