"""Generalized executable memory for single_table_eq_range_aggregate on fact."""

_TARGET_TABLE = "fact"
_TARGET_SHAPE = "single_table_eq_range_aggregate"


def _valid(signature):
    if not isinstance(signature, dict):
        return False
    if signature.get("table") != _TARGET_TABLE:
        return False
    if signature.get("shape") != _TARGET_SHAPE:
        return False
    eq_col = signature.get("eq_col")
    range_col = signature.get("range_col")
    if not isinstance(eq_col, str) or not eq_col:
        return False
    if not isinstance(range_col, str) or not range_col:
        return False
    if not eq_col.replace("_", "").isalnum():
        return False
    if not range_col.replace("_", "").isalnum():
        return False
    return True


def can_handle(signature):
    return _valid(signature)


def propose_index_sql(signature):
    if not _valid(signature):
        return None
    eq_col = signature["eq_col"]
    range_col = signature["range_col"]
    index_name = f"idx_{_TARGET_TABLE}_{eq_col}_{range_col}"
    return (
        f"CREATE INDEX IF NOT EXISTS {index_name} "
        f"ON {_TARGET_TABLE}({eq_col}, {range_col})"
    )


def priority(signature):
    if not _valid(signature):
        return 0.0
    card = signature.get("estimated_cardinality")
    if not isinstance(card, (int, float)) or card <= 0:
        return 1.0
    if card < 1000:
        return 3.0
    if card < 10000:
        return 2.0
    return 1.0
