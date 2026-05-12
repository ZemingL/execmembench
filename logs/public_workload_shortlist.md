# Public Workload Shortlist

Date: 2026-05-11

The next robustness layer should use a public workload with real schemas and
queries. Feasibility on this machine matters more than breadth.

## Candidates

1. **Cardinality Estimation Benchmark (CEB / JOB / JOB-light).**
   - Pros: public query workloads, existing train/test split conventions, links
     to JOB and PostgreSQL workflows, good CIKM fit.
   - Risk: full IMDb setup can be large; the compact query workload may still
     require non-trivial dependencies.
   - Best use here: take query templates and split discipline first; defer full
     data import if time is tight.

2. **Join Order Benchmark (JOB).**
   - Pros: canonical query-optimizer benchmark over IMDb; strong database
     reviewer recognition.
   - Risk: full data download/import is large for this machine and not focused
     on physical-design index maintenance.
   - Best use here: cite as target future public workload; optionally run
     JOB-light queries if setup is feasible.

3. **TPC-H official/dbgen.**
   - Pros: recognizable analytical benchmark family and easy to explain.
   - Risk: current workload is TPC-H-style, not official TPC-H; official
     compliance would require more setup and careful wording.
   - Best use here: avoid claiming compliance; use as conceptual inspiration.

## Decision

For the current CIKM submission window, use the added MySQL endpoint as the
near-term robustness result and list CEB/JOB as planned public-workload
extensions. A rushed partial JOB import would likely create more artifact risk
than review value.
