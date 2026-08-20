# SENTRYGRAPH — MVP Specification

**Problem Statement:** PS 182 — Autonomous Software Dependency Risk Analyzer  
**MVP:** Dependency Intelligence Engine  
**First ecosystem:** Node.js / npm

## 1. Objective

Prove that SENTRYGRAPH can take a real Node.js project, reconstruct its resolved dependency structure, convert it into a canonical supply-chain graph, expose that graph through an API, and provide a basic graph exploration UI.

**MVP flow**

`Project → Ingestion → Resolution → Canonical Graph → API → Visualization`

The MVP deliberately excludes AI, vulnerability intelligence, automated remediation, and advanced optimization.

## 2. In Scope

- Node.js/npm project ingestion
- `package.json` validation
- `package-lock.json` parsing for supported lockfile formats
- Direct dependency extraction
- Transitive dependency extraction
- Resolved package versions
- Multiple-version handling
- Canonical dependency graph construction
- Project/root node
- Graph API
- Basic graph visualization
- Package/node inspection
- Automated tests
- Reproducible benchmark scenarios
- Error handling and documented limitations

## 3. Out of Scope

- AI/LLM analysis
- Predictive/zero-day vulnerability discovery
- Automatic package upgrades
- Automatic pull requests
- Autonomous remediation execution
- Full multi-ecosystem support
- Production SaaS billing/SSO
- Unsupported accuracy/performance claims

## 4. Architecture

```text
Web Frontend
     │
     ▼
API Layer
     │
     ▼
Dependency Intelligence Service
     │
     ├── package.json
     └── package-lock.json
              │
              ▼
      Canonical Graph Model
              │
              ▼
       Graph API / UI
```

## 5. Canonical Model

### Package Node

Minimum fields:

```text
id
name
version
ecosystem
source
is_direct
metadata
```

Node identity must distinguish different resolved versions of the same package.

### Dependency Edge

Minimum fields:

```text
source_node
target_node
relationship = depends_on
dependency_context
```

The graph must preserve direct and transitive relationships.

### Root Project

Represent the analyzed project explicitly so paths can be traced from the project to packages.

## 6. Required Behaviors

### Direct dependencies

```text
app → express
app → lodash
```

must be represented correctly.

### Transitive dependencies

```text
app → A → B → C
```

must preserve all relationships.

### Multiple versions

If two versions of a package are resolved, they must not be incorrectly merged.

### Missing metadata

The engine must distinguish unavailable/unsupported information from known information and must never silently invent metadata.

### Large trees

The engine must remain deterministic and usable as dependency count increases.

## 7. API

Minimum contracts:

### `POST /api/projects/analyze`

Accept a supported project/project reference and return an analysis identifier/status.

### `GET /api/projects/{id}`

Return analysis metadata and summary statistics.

### `GET /api/projects/{id}/graph`

Return the canonical graph.

### `GET /api/projects/{id}/nodes/{node_id}`

Return package/node details and relevant relationships.

## 8. UI

### Project input

- Upload supported project/archive or provide supported reference
- Validation errors
- Analysis status

### Overview

Display:

- total packages
- direct dependencies
- transitive dependencies
- unique package/version combinations
- maximum dependency depth
- duplicated package versions

### Graph explorer

- zoom
- pan
- search
- basic filtering
- node selection
- dependency-path inspection

### Package detail

Display:

- name
- resolved version
- direct/transitive status
- parents
- children
- available metadata

## 9. Benchmark Scenarios

Required:

1. Simple direct-dependency project
2. Multi-level transitive tree
3. Duplicate package versions
4. Missing/incomplete metadata
5. Large dependency tree
6. Invalid/unsupported lockfile
7. Repeated analysis of identical input

Record:

```text
input
expected nodes/edges
actual nodes/edges
pass/fail
execution time
notes
```

## 10. Acceptance Criteria

- [ ] Real Node.js project can be analyzed.
- [ ] Supported `package-lock.json` data is parsed correctly.
- [ ] Direct dependencies are correct.
- [ ] Transitive dependencies are preserved.
- [ ] Multiple resolved versions are distinct.
- [ ] Identical input produces equivalent graph output.
- [ ] Invalid input produces controlled errors.
- [ ] API exposes the canonical graph.
- [ ] UI visualizes and inspects the graph.
- [ ] Automated tests pass.
- [ ] Benchmark scenarios are reproducible.
- [ ] Known limitations are documented.
- [ ] No unsupported claims are made.

## 11. Definition of Done

A reviewer can submit a real Node.js project, inspect the resulting graph, trace direct/transitive relationships, and verify the result against the project's lockfile.

## 12. Next Milestone

**M2 — Vulnerability Intelligence**

`Dependency Graph + Vulnerability Data → Risk-Enriched Graph`

M2 must build on the validated graph core rather than bypass or redefine it.
