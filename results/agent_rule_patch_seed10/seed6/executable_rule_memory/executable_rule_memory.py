"""Generated executable rule memory for index transfer."""
OBSERVATIONS = [{'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'tenant_id', 'range_col': 'event_day', 'estimated_cardinality': 1200}, 'winner': 'eq_range', 'baseline_ms': 58.49871598184109, 'winner_ms': 0.09929039515554905, 'speedup_ms': 58.39942558668554}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'campaign_id', 'range_col': 'event_day', 'estimated_cardinality': 2200}, 'winner': 'eq_range', 'baseline_ms': 59.202336240559816, 'winner_ms': 0.07899012416601181, 'speedup_ms': 59.123346116393805}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'product_id', 'range_col': 'event_day', 'estimated_cardinality': 5000}, 'winner': 'eq_range', 'baseline_ms': 59.46411611512303, 'winner_ms': 0.07332977838814259, 'speedup_ms': 59.39078633673489}, {'signature': {'table': 'fact', 'shape': 'single_table_eq_range_aggregate', 'eq_col': 'category_id', 'range_col': 'event_day', 'estimated_cardinality': 600}, 'winner': 'eq_range', 'baseline_ms': 64.65185596607625, 'winner_ms': 0.12742984108626842, 'speedup_ms': 64.52442612498999}]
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

