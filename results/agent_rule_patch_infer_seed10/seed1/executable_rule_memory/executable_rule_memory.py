"""Generated executable rule memory for index transfer."""
OBSERVATIONS = [{'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'tenant_id', 'range_col': 'event_day', 'estimated_cardinality': 1200}, 'winner': 'eq_range', 'baseline_ms': 59.061815962195396, 'winner_ms': 0.11820951476693153, 'speedup_ms': 58.943606447428465}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'campaign_id', 'range_col': 'event_day', 'estimated_cardinality': 2200}, 'winner': 'eq_range', 'baseline_ms': 76.8216741271317, 'winner_ms': 0.08099013939499855, 'speedup_ms': 76.7406839877367}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'product_id', 'range_col': 'event_day', 'estimated_cardinality': 5000}, 'winner': 'eq_range', 'baseline_ms': 60.99680718034506, 'winner_ms': 0.06530014798045158, 'speedup_ms': 60.93150703236461}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'category_id', 'range_col': 'event_day', 'estimated_cardinality': 600}, 'winner': 'eq_range', 'baseline_ms': 64.09490713849664, 'winner_ms': 0.13318005949258804, 'speedup_ms': 63.96172707900405}]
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

