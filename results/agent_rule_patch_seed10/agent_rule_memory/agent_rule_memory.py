"""Reusable executable memory for single_table_eq_range_aggregate on fact."""

TARGET_TABLE = "fact"
TARGET_SHAPE = "single_table_eq_range_aggregate"


def _is_nonempty_str(value):
    return isinstance(value, str) and len(value) > 0


def can_handle(signature):
    if not isinstance(signature, dict):
        return False
    if signature.get("table") != TARGET_TABLE:
        return False
    if signature.get("shape") != TARGET_SHAPE:
        return False
    if not _is_nonempty_str(signature.get("eq_col")):
        return False
    if not _is_nonempty_str(signature.get("range_col")):
        return False
    return True


def propose_index_sql(signature):
    if not can_handle(signature):
        return None
    eq_col = signature["eq_col"]
    range_col = signature["range_col"]
    table = signature["table"]
    index_name = f"idx_{table}_{eq_col}_{range_col}"
    return (
        f"CREATE INDEX IF NOT EXISTS {index_name} "
        f"ON {table}({eq_col}, {range_col})"
    )


def priority(signature):
    if not can_handle(signature):
        return 0.0
    cardinality = signature.get("estimated_cardinality")
    if isinstance(cardinality, (int, float)) and cardinality > 0:
        return float(cardinality)
    return 1.0
