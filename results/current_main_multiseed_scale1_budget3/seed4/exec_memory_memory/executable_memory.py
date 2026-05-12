"""Generated executable memory for the lifelong optimizer."""
ROUND = 12
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipmode_receipt_commit', 'idx_o_orderdate_custkey']
INDEX_SCORES = {'idx_c_mktsegment_custkey': 1.934731, 'idx_l_orderkey_shipdate': 2.931915, 'idx_l_returnflag_orderkey': 0.785508, 'idx_l_shipmode_receipt_commit': 3.928354, 'idx_l_suppkey_orderkey': 0.627195, 'idx_n_regionkey_nationkey': 0.885735, 'idx_o_custkey_orderdate': 2.988788, 'idx_o_orderdate_custkey': 2.04114}
REPLAY_MEMORY = [('q6_discount_revenue', [1680, 2045, 0.04, 0.08, 14]), ('q6_discount_revenue', [941, 1306, 0.05, 0.06, 26]), ('q6_discount_revenue', [190, 555, 0.02, 0.1, 20]), ('q3_shipping_priority', ['MACHINERY', 525, 2117]), ('q6_discount_revenue', [1182, 1547, 0.02, 0.1, 21]), ('q3_shipping_priority', ['MACHINERY', 690, 2044]), ('q6_discount_revenue', [34, 399, 0.04, 0.1, 28]), ('q3_shipping_priority', ['MACHINERY', 1238, 603]), ('q5_regional_revenue', ['MIDDLE EAST', 481, 846]), ('q6_discount_revenue', [1608, 1973, 0.04, 0.08, 25]), ('q3_shipping_priority', ['HOUSEHOLD', 1143, 715]), ('q5_regional_revenue', ['MIDDLE EAST', 1736, 2101]), ('q6_discount_revenue', [201, 566, 0.02, 0.1, 18]), ('q3_shipping_priority', ['BUILDING', 952, 1852]), ('q5_regional_revenue', ['ASIA', 1003, 1368]), ('q10_returned_customers', [825, 945]), ('q6_discount_revenue', [154, 519, 0.04, 0.06, 29]), ('q3_shipping_priority', ['AUTOMOBILE', 1642, 2150]), ('q5_regional_revenue', ['ASIA', 13, 378]), ('q10_returned_customers', [555, 675]), ('q6_discount_revenue', [993, 1358, 0.04, 0.06, 12]), ('q3_shipping_priority', ['BUILDING', 1207, 581]), ('q5_regional_revenue', ['AFRICA', 394, 759]), ('q10_returned_customers', [1474, 1594]), ('q12_shipmode_priority', ['TRUCK', 'TRUCK', 1661, 2026]), ('q6_discount_revenue', [607, 972, 0.02, 0.06, 32]), ('q3_shipping_priority', ['FURNITURE', 454, 1872]), ('q5_regional_revenue', ['EUROPE', 139, 504]), ('q10_returned_customers', [80, 200]), ('q12_shipmode_priority', ['MAIL', 'AIR', 817, 1182]), ('q6_discount_revenue', [360, 725, 0.04, 0.08, 31]), ('q3_shipping_priority', ['FURNITURE', 473, 1383]), ('q5_regional_revenue', ['EUROPE', 895, 1260]), ('q10_returned_customers', [375, 495]), ('q12_shipmode_priority', ['SHIP', 'AIR', 479, 844]), ('q14_promo_revenue', [705, 735]), ('q6_discount_revenue', [4, 369, 0.04, 0.06, 16]), ('q3_shipping_priority', ['AUTOMOBILE', 684, 1130]), ('q5_regional_revenue', ['AFRICA', 735, 1100]), ('q10_returned_customers', [890, 1010]), ('q12_shipmode_priority', ['TRUCK', 'TRUCK', 592, 957]), ('q14_promo_revenue', [1957, 1987])]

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
