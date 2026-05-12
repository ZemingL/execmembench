"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.948577, 'idx_l_orderkey_shipdate': 2.24019, 'idx_l_shipmode_receipt_commit': 4.456015, 'idx_l_suppkey_orderkey': 1.948546, 'idx_o_custkey_orderdate': 2.507336, 'idx_o_orderdate_custkey': 5.13441}
REPLAY_MEMORY = [('q6_discount_revenue', [402, 767, 0.04, 0.06, 17]), ('q6_discount_revenue', [643, 1008, 0.05, 0.1, 28]), ('q6_discount_revenue', [625, 990, 0.04, 0.1, 16]), ('q3_shipping_priority', ['BUILDING', 1400, 878]), ('q6_discount_revenue', [1411, 1776, 0.04, 0.1, 30]), ('q3_shipping_priority', ['MACHINERY', 1201, 706]), ('q6_discount_revenue', [759, 1124, 0.05, 0.1, 32]), ('q3_shipping_priority', ['BUILDING', 1112, 1914]), ('q5_regional_revenue', ['AMERICA', 1620, 1985]), ('q6_discount_revenue', [593, 958, 0.02, 0.08, 12]), ('q3_shipping_priority', ['MACHINERY', 592, 583]), ('q5_regional_revenue', ['MIDDLE EAST', 1306, 1671]), ('q6_discount_revenue', [1307, 1672, 0.04, 0.06, 24]), ('q3_shipping_priority', ['HOUSEHOLD', 614, 2185]), ('q5_regional_revenue', ['AMERICA', 1392, 1757]), ('q10_returned_customers', [62, 182]), ('q6_discount_revenue', [232, 597, 0.04, 0.06, 15]), ('q3_shipping_priority', ['AUTOMOBILE', 1329, 849]), ('q5_regional_revenue', ['ASIA', 1274, 1639]), ('q10_returned_customers', [208, 328]), ('q6_discount_revenue', [226, 591, 0.04, 0.06, 19]), ('q3_shipping_priority', ['BUILDING', 1465, 1167]), ('q5_regional_revenue', ['ASIA', 289, 654]), ('q10_returned_customers', [1528, 1648]), ('q12_shipmode_priority', ['SHIP', 'SHIP', 1518, 1883]), ('q6_discount_revenue', [670, 1035, 0.04, 0.08, 16]), ('q3_shipping_priority', ['BUILDING', 1229, 1274]), ('q5_regional_revenue', ['AFRICA', 96, 461]), ('q10_returned_customers', [48, 168]), ('q12_shipmode_priority', ['MAIL', 'RAIL', 1838, 2203]), ('q6_discount_revenue', [185, 550, 0.02, 0.06, 17]), ('q3_shipping_priority', ['HOUSEHOLD', 408, 1305]), ('q5_regional_revenue', ['ASIA', 1302, 1667]), ('q10_returned_customers', [1177, 1297]), ('q12_shipmode_priority', ['TRUCK', 'SHIP', 1306, 1671]), ('q14_promo_revenue', [1342, 1372]), ('q6_discount_revenue', [1326, 1691, 0.05, 0.08, 13]), ('q3_shipping_priority', ['MACHINERY', 707, 1388]), ('q5_regional_revenue', ['AFRICA', 1386, 1751]), ('q10_returned_customers', [1653, 1773]), ('q12_shipmode_priority', ['RAIL', 'AIR', 471, 836]), ('q14_promo_revenue', [698, 728])]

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
