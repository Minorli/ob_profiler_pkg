# Change: Add insurance-scale profiling harness

## Why
Production packages are large (thousands of lines, tens of thousands in body) with many types and procedures. We need a realistic, insurance-domain workload to validate the profiler and to reproduce slow hotspots in OceanBase.

## What Changes
- Add a generator script that emits a large insurance-style PL/SQL package spec + body with configurable size and deterministic output.
- Add a deploy helper that executes the generated SQL via `obclient`.
- Add a sample run script/guide snippet that profiles the entry procedure.
- Add lightweight tests for generator output shape (size, key tokens, deterministic seed).

## Impact
- Affected specs: new capability `profiling-harness`
- Affected code: new scripts under this repo; no changes to existing profiler runtime behavior
