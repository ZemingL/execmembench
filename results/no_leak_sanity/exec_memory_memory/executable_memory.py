"""Generated executable memory for the lifelong optimizer."""
ROUND = 4
INDEX_BUDGET = 3
ACTIVE_INDEXES = ['idx_l_orderkey_shipdate', 'idx_o_custkey_orderdate']
REPLAY_MEMORY = [('q6_discount_revenue', [383, 748, 0.02, 0.08, 23]), ('q6_discount_revenue', [473, 838, 0.04, 0.06, 17]), ('q6_discount_revenue', [102, 467, 0.05, 0.08, 18]), ('q3_shipping_priority', ['BUILDING', 541, 1836]), ('q6_discount_revenue', [260, 625, 0.04, 0.1, 15]), ('q3_shipping_priority', ['FURNITURE', 1080, 726])]

def should_keep_index(index_name):
    return index_name in ACTIVE_INDEXES

def replay_count():
    return len(REPLAY_MEMORY)
