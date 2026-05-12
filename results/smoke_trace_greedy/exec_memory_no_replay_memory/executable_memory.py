"""Generated executable memory for the lifelong optimizer."""
ROUND = 5
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_o_custkey_orderdate', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 2.579811, 'idx_l_orderkey_shipdate': 7.132703, 'idx_l_shipdate_discount_quantity': 1.693296, 'idx_o_custkey_orderdate': 2.249019, 'idx_o_orderdate_custkey': 2.289653}
REPLAY_MEMORY = [('q6_discount_revenue', [1722, 2087, 0.04, 0.1, 27]), ('q6_discount_revenue', [1116, 1481, 0.05, 0.06, 24]), ('q6_discount_revenue', [1283, 1648, 0.04, 0.06, 27]), ('q6_discount_revenue', [1451, 1816, 0.04, 0.08, 17]), ('q6_discount_revenue', [221, 586, 0.05, 0.1, 20]), ('q6_discount_revenue', [746, 1111, 0.04, 0.1, 22]), ('q6_discount_revenue', [13, 378, 0.05, 0.08, 13]), ('q6_discount_revenue', [698, 1063, 0.05, 0.1, 20]), ('q6_discount_revenue', [1076, 1441, 0.05, 0.06, 30]), ('q6_discount_revenue', [1714, 2079, 0.05, 0.08, 21]), ('q6_discount_revenue', [1452, 1817, 0.02, 0.1, 14]), ('q6_discount_revenue', [363, 728, 0.04, 0.1, 29]), ('q6_discount_revenue', [1304, 1669, 0.04, 0.1, 25]), ('q6_discount_revenue', [1686, 2051, 0.04, 0.1, 18]), ('q6_discount_revenue', [624, 989, 0.04, 0.08, 22]), ('q6_discount_revenue', [368, 733, 0.04, 0.1, 25]), ('q3_shipping_priority', ['FURNITURE', 1021, 1260]), ('q6_discount_revenue', [1232, 1597, 0.05, 0.08, 15]), ('q6_discount_revenue', [463, 828, 0.02, 0.06, 19]), ('q3_shipping_priority', ['MACHINERY', 994, 2003]), ('q3_shipping_priority', ['MACHINERY', 545, 1701]), ('q6_discount_revenue', [1020, 1385, 0.04, 0.1, 27]), ('q6_discount_revenue', [1352, 1717, 0.04, 0.1, 28]), ('q6_discount_revenue', [684, 1049, 0.04, 0.06, 19]), ('q6_discount_revenue', [614, 979, 0.05, 0.06, 27]), ('q6_discount_revenue', [108, 473, 0.02, 0.08, 15]), ('q3_shipping_priority', ['BUILDING', 1683, 1461]), ('q3_shipping_priority', ['FURNITURE', 1222, 599]), ('q6_discount_revenue', [891, 1256, 0.02, 0.08, 14]), ('q6_discount_revenue', [165, 530, 0.04, 0.1, 17]), ('q6_discount_revenue', [731, 1096, 0.05, 0.06, 23]), ('q6_discount_revenue', [161, 526, 0.05, 0.1, 28]), ('q6_discount_revenue', [907, 1272, 0.04, 0.08, 27]), ('q6_discount_revenue', [143, 508, 0.04, 0.06, 18]), ('q3_shipping_priority', ['BUILDING', 1294, 500]), ('q5_regional_revenue', ['ASIA', 1132, 1497]), ('q6_discount_revenue', [663, 1028, 0.04, 0.08, 31]), ('q3_shipping_priority', ['AUTOMOBILE', 608, 1515]), ('q5_regional_revenue', ['MIDDLE EAST', 9, 374]), ('q6_discount_revenue', [733, 1098, 0.02, 0.08, 31]), ('q5_regional_revenue', ['MIDDLE EAST', 283, 648]), ('q3_shipping_priority', ['HOUSEHOLD', 1392, 2162]), ('q5_regional_revenue', ['MIDDLE EAST', 729, 1094]), ('q6_discount_revenue', [1496, 1861, 0.04, 0.08, 32]), ('q5_regional_revenue', ['AFRICA', 1501, 1866]), ('q6_discount_revenue', [1636, 2001, 0.02, 0.1, 21])]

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
