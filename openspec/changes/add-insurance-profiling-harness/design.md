# Design: Insurance-Scale Profiling Harness

## Goals
- Generate a large PL/SQL package (spec + body) that resembles insurance业务逻辑结构.
- Ensure output compiles on OceanBase Oracle tenant without external table dependencies.
- Provide deterministic output for reproducible profiling runs.

## Package Structure (Proposed)
- Package name: `INSURANCE_WORKLOAD_PKG`
- Entry procedure: `run_profile_workload`
- Supporting procedures grouped by domain:
  - Policy: `calc_premium`, `issue_policy`, `renew_policy`, `cancel_policy`
  - Claims: `init_claim`, `adjudicate_claim`, `pay_claim`
  - Underwriting: `score_risk`, `load_factors`, `apply_limits`
  - Agent/Channel: `calc_commission`, `assign_agent`
  - Common utils: `normalize_id`, `hash_payload`, `burn_cpu`
- Types:
  - Records for policy/claim/beneficiary
  - Table/associative array types
  - Scalar aliases (e.g., money, rate, percent)

## Generator Parameters
- `--proc-count`: number of generated procedures
- `--lines-per-proc`: filler lines per procedure to reach target size
- `--type-count`: number of custom types
- `--param-count`: parameters per procedure (mix of IN/OUT/IN OUT)
- `--seed`: RNG seed for deterministic generation
- `--out`: output SQL path

## Workload Behavior
- Entry procedure calls a subset of generated procedures in deterministic order.
- Each procedure contains CPU loops, simple string math, and collection operations.
- Optional sleep uses `DBMS_LOCK.SLEEP` wrapped in exception handling.

## Output Contract
- Single `.sql` file containing package spec + `/` + package body + `/`.
- No external table references.
- Compatible with obclient execution in a single session.
