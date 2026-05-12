"""Reusable executable memory for single_table_eq_range_aggregate on fact."""

TARGET_TABLE = "fact"
TARGET_SHAPE = "single_table_eq_range_aggregate"


def _matches_shape(signature):
    if not isinstance(signature, dict):
        return False
    if signature.get("table") != TARGET_TABLE:
        return False
    if signature.get("shape") != TARGET_SHAPE:
        return False
    eq_col = signature.get("eq_col")
    range_col = signature.get("range_col")
    if not isinstance(eq_col, str) or not eq_col:
        return False
    if not isinstance(range_col, str) or not range_col:
        return False
    return True


def can_handle(signature):
    return _matches_shape(signature)


def propose_index_sql(signature):
    if not _matches_shape(signature):
        return None
    eq_col = signature["eq_col"]
    range_col = signature["range_col"]
    index_name = "idx_" + TARGET_TABLE + "_" + eq_col + "_" + range_col
    return (
        "CREATE INDEX IF NOT EXISTS "
        + index_name
        + " ON "
        + TARGET_TABLE
        + "("
        + eq_col
        + ", "
        + range_col
        + ")"
    )


def priority(signature):
    if not _matches_shape(signature):
        return 0.0
    card = signature.get("estimated_cardinality")
    if isinstance(card, (int, float)) and card > 0:
        return float(card)
    return 1.0
