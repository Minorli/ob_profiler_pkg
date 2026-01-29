# Project Context

## Purpose
OceanBase (Oracle tenant) profiling helper to locate slow PL/SQL package/package body hotspots.
The tool drives `DBMS_PROFILER`, extracts run data, and reports hot lines with context.

## Tech Stack
- Language: Python 3
- CLI Tools: obclient (OceanBase), optional oracledb (Oracle)
- Architecture: CLI utility that executes profiling runs and prints reports

## Project Conventions
- Pythonic, minimal dependencies.
- Prefer obclient for OceanBase; avoid oracledb thin for OB.
- Keep credentials out of source control.

## Important Constraints
- Profiling requires `DBMS_PROFILER` privileges and profiler tables.
- obclient execution should be single-session for start/call/stop to keep run data consistent.
