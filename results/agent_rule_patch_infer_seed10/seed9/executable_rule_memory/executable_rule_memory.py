"""Generated executable rule memory for index transfer."""
OBSERVATIONS = [{'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'tenant_id', 'range_col': 'event_day', 'estimated_cardinality': 1200}, 'winner': 'eq_range', 'baseline_ms': 58.08846582658589, 'winner_ms': 0.07317005656659603, 'speedup_ms': 58.01529577001929}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'campaign_id', 'range_col': 'event_day', 'estimated_cardinality': 2200}, 'winner': 'eq_range', 'baseline_ms': 58.0896467436105, 'winner_ms': 0.0735295470803976, 'speedup_ms': 58.016117196530104}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'product_id', 'range_col': 'event_day', 'estimated_cardinality': 5000}, 'winner': 'eq_range', 'baseline_ms': 59.405535692349076, 'winner_ms': 0.07005990482866764, 'speedup_ms': 59.33547578752041}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'category_id', 'range_col': 'event_day', 'estimated_cardinality': 600}, 'winner': 'eq_range', 'baseline_ms': 62.49072658829391, 'winner_ms': 0.1215201336890459, 'speedup_ms': 62.369206454604864}]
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

