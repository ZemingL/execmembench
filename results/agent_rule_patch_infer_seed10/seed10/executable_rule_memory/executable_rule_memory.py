"""Generated executable rule memory for index transfer."""
OBSERVATIONS = [{'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'tenant_id', 'range_col': 'event_day', 'estimated_cardinality': 1200}, 'winner': 'eq_range', 'baseline_ms': 76.43507607281208, 'winner_ms': 0.11756015010178089, 'speedup_ms': 76.3175159227103}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'campaign_id', 'range_col': 'event_day', 'estimated_cardinality': 2200}, 'winner': 'eq_range', 'baseline_ms': 59.29450714029372, 'winner_ms': 0.0792001374065876, 'speedup_ms': 59.21530700288713}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'product_id', 'range_col': 'event_day', 'estimated_cardinality': 5000}, 'winner': 'eq_range', 'baseline_ms': 63.16614570096135, 'winner_ms': 0.07171975448727608, 'speedup_ms': 63.094425946474075}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'category_id', 'range_col': 'event_day', 'estimated_cardinality': 600}, 'winner': 'eq_range', 'baseline_ms': 68.82904609665275, 'winner_ms': 0.10646018199622631, 'speedup_ms': 68.72258591465652}]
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

