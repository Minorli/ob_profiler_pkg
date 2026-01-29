## ADDED Requirements

### Requirement: Generate insurance-scale PL/SQL workload
The system SHALL provide a generator that emits a PL/SQL package spec and body representing insurance-domain workflows.

#### Scenario: Create a large package
- **WHEN** the user runs the generator with size parameters
- **THEN** the output SHALL include a package spec and body with the requested counts for types and procedures
- **AND** the output SHALL include an entry procedure that can be invoked for profiling

### Requirement: Deterministic output
The system SHALL support a seed parameter to produce deterministic output.

#### Scenario: Same seed, same output
- **WHEN** the user runs the generator twice with the same parameters and seed
- **THEN** the generated SQL files SHALL be identical

### Requirement: Deploy via obclient
The system SHALL provide a helper that executes the generated SQL through obclient in a single session.

#### Scenario: Deploy to OceanBase
- **WHEN** the user runs the deploy helper with valid obclient configuration
- **THEN** the package SHALL be created or replaced without external dependencies

### Requirement: Entry procedure workload
The entry procedure SHALL execute multiple internal procedures and include CPU-bound logic and optional sleep logic.

#### Scenario: Profile entry procedure
- **WHEN** the user profiles the entry procedure
- **THEN** profiler output SHALL include entries attributable to the generated package
