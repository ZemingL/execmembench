"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 3.681388, 'idx_l_orderkey_shipdate': 2.835729, 'idx_l_shipmode_receipt_commit': 5.010247, 'idx_l_suppkey_orderkey': 0.867096, 'idx_n_regionkey_nationkey': 2.550036, 'idx_o_custkey_orderdate': 2.153066, 'idx_o_orderdate_custkey': 4.126706, 'idx_s_nationkey_suppkey': 0.549921}
REPLAY_MEMORY = [('q6_discount_revenue', [383, 748, 0.02, 0.08, 23]), ('q6_discount_revenue', [473, 838, 0.04, 0.06, 17]), ('q6_discount_revenue', [102, 467, 0.05, 0.08, 18]), ('q3_shipping_priority', ['BUILDING', 541, 1836]), ('q6_discount_revenue', [260, 625, 0.04, 0.1, 15]), ('q3_shipping_priority', ['FURNITURE', 1080, 726]), ('q6_discount_revenue', [239, 604, 0.04, 0.08, 29]), ('q3_shipping_priority', ['MACHINERY', 1380, 684]), ('q5_regional_revenue', ['AMERICA', 1554, 1919]), ('q6_discount_revenue', [809, 1174, 0.02, 0.1, 18]), ('q3_shipping_priority', ['HOUSEHOLD', 1493, 1933]), ('q5_regional_revenue', ['ASIA', 1382, 1747]), ('q6_discount_revenue', [773, 1138, 0.05, 0.08, 23]), ('q3_shipping_priority', ['HOUSEHOLD', 409, 1103]), ('q5_regional_revenue', ['EUROPE', 836, 1201]), ('q10_returned_customers', [1256, 1376]), ('q6_discount_revenue', [1786, 2151, 0.02, 0.06, 31]), ('q3_shipping_priority', ['FURNITURE', 1056, 433]), ('q5_regional_revenue', ['EUROPE', 375, 740]), ('q10_returned_customers', [1908, 2028]), ('q6_discount_revenue', [991, 1356, 0.04, 0.08, 22]), ('q3_shipping_priority', ['AUTOMOBILE', 1032, 848]), ('q5_regional_revenue', ['AMERICA', 1490, 1855]), ('q10_returned_customers', [1995, 2115]), ('q12_shipmode_priority', ['MAIL', 'SHIP', 487, 852]), ('q6_discount_revenue', [23, 388, 0.04, 0.1, 18]), ('q3_shipping_priority', ['BUILDING', 1292, 1893]), ('q5_regional_revenue', ['AMERICA', 222, 587]), ('q10_returned_customers', [31, 151]), ('q12_shipmode_priority', ['AIR', 'SHIP', 534, 899]), ('q6_discount_revenue', [1550, 1915, 0.05, 0.08, 17]), ('q3_shipping_priority', ['MACHINERY', 1438, 585]), ('q5_regional_revenue', ['AFRICA', 1479, 1844]), ('q10_returned_customers', [115, 235]), ('q12_shipmode_priority', ['RAIL', 'RAIL', 1713, 2078]), ('q14_promo_revenue', [1023, 1053]), ('q6_discount_revenue', [1097, 1462, 0.02, 0.06, 19]), ('q3_shipping_priority', ['BUILDING', 603, 854]), ('q5_regional_revenue', ['AFRICA', 1340, 1705]), ('q10_returned_customers', [1617, 1737]), ('q12_shipmode_priority', ['RAIL', 'SHIP', 833, 1198]), ('q14_promo_revenue', [1100, 1130])]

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
