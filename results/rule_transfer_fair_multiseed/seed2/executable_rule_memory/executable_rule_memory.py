"""Generated executable rule memory for index transfer."""
OBSERVATIONS = [{'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'tenant_id', 'range_col': 'event_day', 'estimated_cardinality': 1200}, 'winner': 'eq_range', 'baseline_ms': 58.125325944274664, 'winner_ms': 0.09158998727798462, 'speedup_ms': 58.03373595699668}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'campaign_id', 'range_col': 'event_day', 'estimated_cardinality': 2200}, 'winner': 'eq_range', 'baseline_ms': 63.90435714274645, 'winner_ms': 0.07523992098867893, 'speedup_ms': 63.82911722175777}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'product_id', 'range_col': 'event_day', 'estimated_cardinality': 5000}, 'winner': 'eq_range', 'baseline_ms': 63.178555807098746, 'winner_ms': 0.07566972635686398, 'speedup_ms': 63.10288608074188}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'category_id', 'range_col': 'event_day', 'estimated_cardinality': 600}, 'winner': 'eq_range', 'baseline_ms': 64.76064585149288, 'winner_ms': 0.11705025099217892, 'speedup_ms': 64.6435956005007}]
EQ_RANGE_SUPPORT = 4

def can_handle(signature):
    return (
        signature.get('table') == 'fact'
        and signature.get('shape') == 'single_table_eq_range_aggregate'
        and signature.get('range_col') == 'event_day'
        and EQ_RANGE_SUPPORT >= 3
    )

def propose_index_sql(signature):
    if not can_handle(signature):
        return None
    eq_col = signature['eq_col']
    range_col = signature['range_col']
    return f'CREATE INDEX IF NOT EXISTS idx_rule_{eq_col}_{range_col} ON fact({eq_col}, {range_col})'

def priority(signature):
    return float(signature.get('estimated_cardinality', 0))

