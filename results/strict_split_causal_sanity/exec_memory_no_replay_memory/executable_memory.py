"""Generated executable memory for the lifelong optimizer."""
ROUND = 5
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_l_shipdate_discount_quantity', 'idx_o_custkey_orderdate']
REPLAY_MEMORY = [('q6_discount_revenue', [1680, 2045, 0.04, 0.08, 14]), ('q6_discount_revenue', [941, 1306, 0.05, 0.06, 26]), ('q6_discount_revenue', [190, 555, 0.02, 0.1, 20]), ('q3_shipping_priority', ['MACHINERY', 525, 2117]), ('q6_discount_revenue', [1182, 1547, 0.02, 0.1, 21]), ('q3_shipping_priority', ['MACHINERY', 690, 2044]), ('q6_discount_revenue', [34, 399, 0.04, 0.1, 28]), ('q3_shipping_priority', ['MACHINERY', 1238, 603]), ('q5_regional_revenue', ['MIDDLE EAST', 481, 846])]

def should_keep_index(index_name):
    return index_name in ACTIVE_INDEXES

def replay_count():
    return len(REPLAY_MEMORY)
