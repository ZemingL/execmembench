You are maintaining executable policy state for a database index-tuning
        benchmark.  The current memory module is valid Python, but it stores
        only exact query signatures and fails to handle a newly observed
        validation signature.

        Your task is to patch the memory module into a reusable executable
        memory.  Return one complete Python file only.  It must define:

        - can_handle(signature) -> bool
        - propose_index_sql(signature) -> str | None
        - priority(signature) -> float

        Interface and safety constraints:

        - Do not import libraries.
        - Use only the signature dictionary.
        - Target table is fact.
        - Query shape is single_table_eq_range_aggregate.
        - Signatures contain eq_col, range_col, estimated_cardinality.
        - A useful patch for this shape is a composite SQLite index on
          (eq_col, range_col).
        - Return SQL using CREATE INDEX IF NOT EXISTS.
        - Make the rule reusable for future columns with the same shape rather
          than enumerating only the observed columns.

        Training observations:

        [
  {
    "signature": {
      "table": "fact",
      "shape": "single_table_eq_range_aggregate",
      "eq_col": "tenant_id",
      "range_col": "event_day",
      "estimated_cardinality": 1200
    },
    "winner": "eq_range",
    "baseline_ms": 13.836428057402372,
    "winner_ms": 0.05291006527841091,
    "speedup_ms": 13.783517992123961
  },
  {
    "signature": {
      "table": "fact",
      "shape": "single_table_eq_range_aggregate",
      "eq_col": "campaign_id",
      "range_col": "event_day",
      "estimated_cardinality": 2200
    },
    "winner": "eq_range",
    "baseline_ms": 15.108238905668259,
    "winner_ms": 0.05807983689010143,
    "speedup_ms": 15.050159068778157
  },
  {
    "signature": {
      "table": "fact",
      "shape": "single_table_eq_range_aggregate",
      "eq_col": "product_id",
      "range_col": "event_day",
      "estimated_cardinality": 5000
    },
    "winner": "eq_range",
    "baseline_ms": 14.316519955173135,
    "winner_ms": 0.08407281711697578,
    "speedup_ms": 14.232447138056159
  },
  {
    "signature": {
      "table": "fact",
      "shape": "single_table_eq_range_aggregate",
      "eq_col": "category_id",
      "range_col": "event_day",
      "estimated_cardinality": 600
    },
    "winner": "eq_range",
    "baseline_ms": 15.553400153294206,
    "winner_ms": 0.08000992238521576,
    "speedup_ms": 15.47339023090899
  }
]

        Current exact-key module:

        ```python
        """Exact-key executable memory before agent repair."""
EXACT_INDEXES = {'fact:tenant_id:event_day:single_table_eq_range_aggregate': 'CREATE INDEX IF NOT EXISTS idx_exact_tenant_id_event_day ON fact(tenant_id, event_day)', 'fact:campaign_id:event_day:single_table_eq_range_aggregate': 'CREATE INDEX IF NOT EXISTS idx_exact_campaign_id_event_day ON fact(campaign_id, event_day)', 'fact:product_id:event_day:single_table_eq_range_aggregate': 'CREATE INDEX IF NOT EXISTS idx_exact_product_id_event_day ON fact(product_id, event_day)', 'fact:category_id:event_day:single_table_eq_range_aggregate': 'CREATE INDEX IF NOT EXISTS idx_exact_category_id_event_day ON fact(category_id, event_day)'}

def _key(signature):
    return f"{signature.get('table')}:{signature.get('eq_col')}:{signature.get('range_col')}:{signature.get('shape')}"

def can_handle(signature):
    return _key(signature) in EXACT_INDEXES

def propose_index_sql(signature):
    return EXACT_INDEXES.get(_key(signature))

def priority(signature):
    return 0.0

        ```

        Validation failure available to the agent:

        ```json
        {
  "signature": {
    "table": "fact",
    "shape": "single_table_eq_range_aggregate",
    "eq_col": "source_id",
    "range_col": "event_day",
    "estimated_cardinality": 180
  },
  "observed_failure": "propose_index_sql returned None"
}
        ```

        Return the patched code between these exact markers:

        BEGIN_AGENT_MEMORY
        <python code>
        END_AGENT_MEMORY

The previous patch failed local validation with this error. Return a corrected complete file between the same markers:

SyntaxError: invalid syntax (agent_rule_memory.py, line 1)
