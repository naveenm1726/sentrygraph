# SENTRYGRAPH — Product Requirements Document

**Problem Statement:** PS 182 — Autonomous Software Dependency Risk Analyzer  
**Product:** SENTRYGRAPH  
**Status:** Product/technical specification  
**Primary users:** Developers, security engineers, DevSecOps teams, engineering leads

## 1. Product Summary

SENTRYGRAPH is a software supply-chain dependency risk analysis platform that transforms a project's dependency structure into an explainable graph and progressively enriches that graph with vulnerability, risk, prioritization, compatibility, and remediation intelligence.

Core principle:

> **Understand the dependency graph first; make risk and remediation decisions from verified context rather than a flat vulnerability list.**

## 2. Problem

Modern applications contain large direct and transitive dependency trees. A flat dependency list does not adequately show:

- how a package enters an application
- which dependency introduces it
- how deeply it is nested
- whether multiple versions coexist
- which dependency paths are affected
- what remediation impact may result

SENTRYGRAPH treats the dependency structure as a graph and uses that context as the foundation for later security and remediation decisions.

## 3. Product Vision

SENTRYGRAPH should answer:

1. What does this project depend on?
2. How are those dependencies connected?
3. Where does a risky package enter the project?
4. Which risks matter most in this project's context?
5. What remediation options are feasible?
6. What compatibility/blast-radius trade-offs accompany each option?

## 4. Product Principles

### Evidence over buzzwords

Claims such as "AI improves prioritization" require experiments.

### Graph correctness first

Higher-level intelligence is only useful when the underlying graph is correct.

### Explainability

Important findings and recommendations must be traceable to dependency relationships and evidence.

### Modularity

New ecosystems, intelligence sources and algorithms must be addable without rewriting the graph core.

### Safe automation

Recommendations must be gated by compatibility and validation before any automated change is considered.

### Benchmark-first development

Major capabilities must have repeatable datasets/scenarios and baselines.

## 5. Target Users

### Developers
Dependency structure, transitive exposure, versions and upgrade implications.

### Security engineers
Vulnerability investigation, prioritization, dependency paths and impact.

### DevSecOps/platform teams
Repeatable project analysis, APIs, scalable workflows and measurable risk.

### Engineering leads
Project risk visibility, remediation trade-offs and compatibility information.

## 6. User Journey

```text
Select / Upload Project
        ↓
Validate Project
        ↓
Dependency Ingestion
        ↓
Dependency Resolution
        ↓
Canonical Dependency Graph
        ↓
Graph Overview / Exploration
        ↓
Vulnerability Enrichment
        ↓
Risk Context
        ↓
Prioritization
        ↓
Remediation Planning
        ↓
Compatibility Validation
```

## 7. Functional Requirements

### FR-01 Project ingestion
Accept a supported software project or project reference. Node.js/npm is first.

### FR-02 Project validation
Detect required metadata and return explicit errors for malformed/unsupported inputs.

### FR-03 Dependency extraction
Extract dependency relationships from supported manifests/lockfiles.

### FR-04 Resolved versions
Represent resolved package versions, not only declared ranges.

### FR-05 Graph construction
Represent project/root, package nodes, dependency edges, version identity, and direct/transitive context.

### FR-06 Graph exploration
Allow inspection of nodes, parents, children, and dependency paths.

### FR-07 Vulnerability enrichment
Later milestone: associate supported vulnerability intelligence with graph nodes while keeping this layer separate from graph construction.

### FR-08 Risk context
Later milestone: calculate contextual risk signals from graph + vulnerability information.

### FR-09 Prioritization
Later milestone: rank risks with an explicit scoring methodology. AI/ML is permitted only if experimentally evaluated against baselines.

### FR-10 Remediation planning
Identify candidate upgrade/replacement actions when sufficient data exists.

### FR-11 Compatibility evaluation
Evaluate relevant dependency constraints before recommending remediation.

### FR-12 Benchmarking
Provide repeatable benchmark execution and result recording.

## 8. Non-Functional Requirements

### Correctness
Dependency graph correctness is the primary M1 requirement.

### Determinism
Identical supported inputs should produce equivalent canonical graphs.

### Performance
Support progressively larger graphs without redesigning the graph core. Targets will be established from measurements.

### Security
Treat analyzed project files as untrusted. Required controls include:

- input validation
- safe archive extraction
- path traversal protection
- resource limits
- controlled subprocess execution
- secrets exclusion from logs
- secure API handling

### Explainability
Retain enough context to explain findings and recommendations.

### Maintainability
Dependency, vulnerability, risk, remediation, API and frontend modules must remain separately testable.

## 9. System Architecture

```text
┌──────────────────────────────────────────────────────┐
│                    SENTRYGRAPH UI                    │
│ Project Input • Graph Explorer • Risk • Remediation │
└──────────────────────────┬───────────────────────────┘
                           ↓
┌──────────────────────────────────────────────────────┐
│                       API LAYER                       │
└──────────────────────────┬───────────────────────────┘
                           ↓
       ┌───────────────────┼───────────────────┐
       ↓                   ↓                   ↓
Dependency Engine   Vulnerability Layer   Benchmarking
       │                   │
       └──────────┬────────┘
                  ↓
┌──────────────────────────────────────────────────────┐
│              CANONICAL GRAPH MODEL                   │
│ Nodes • Versions • Edges • Context • Paths          │
└──────────────────────────┬───────────────────────────┘
                           ↓
                 Risk / Prioritization
                           ↓
              Remediation / Compatibility
```

## 10. Technology Direction

### Initial ecosystem
Node.js/npm using project metadata and `package-lock.json`.

### Backend
Python with an API framework such as FastAPI and modular analysis services.

### Frontend
Modern web frontend with interactive graph visualization.

### Evaluation
Python-based benchmark tooling with reproducible fixtures.

Exact libraries are implementation decisions and must be selected for correctness, maintainability, licensing and performance.

## 11. Data Model

### Project

```text
id
name
ecosystem
source
analysis_status
created_at
metadata
```

### PackageNode

```text
id
name
version
ecosystem
source
direct/transitive context
metadata
```

### DependencyEdge

```text
source_node
target_node
relationship
dependency_context
```

### Future Vulnerability

```text
identifier
affected_package
affected_versions
severity
evidence
source
metadata
```

### Future Risk

```text
package_node
vulnerability
graph_context
risk_score
contributing_factors
evidence
```

### Future RemediationCandidate

```text
affected_node
target_version
action
compatibility_result
expected_impact
confidence
evidence
```

## 12. Roadmap

### Phase 0 — Foundation
Repository, coding standards, CI/tests, documentation, API skeleton, frontend skeleton.

### Phase 1 — Dependency Intelligence
npm ingestion, lockfile parser, resolver, canonical graph, API, visualization, benchmark fixtures.

### Phase 2 — Vulnerability Intelligence
Vulnerability source integration, package/version matching, evidence retention, matching tests.

### Phase 3 — Risk Context & Prioritization
Graph-aware risk signals and ranking. Compare against baseline ranking strategies.

### Phase 4 — Remediation & Compatibility
Upgrade/replacement candidates, dependency constraints, compatibility and blast-radius analysis.

### Phase 5 — Optimization & Benchmarking
Ranking quality, remediation success, false positives, latency, scalability, explainability.

### Phase 6 — SIH Hardening
Polished UI, reproducible demos, benchmark evidence, failure cases, architecture documentation and presentation evidence.

## 13. MVP vs Full Product

| Capability | MVP | Full SENTRYGRAPH |
|---|---:|---:|
| Node.js ingestion | Yes | Yes |
| npm lockfile parsing | Yes | Yes |
| Direct graph | Yes | Yes |
| Transitive graph | Yes | Yes |
| Multiple versions | Yes | Yes |
| Graph visualization | Yes | Yes |
| Vulnerability enrichment | No | Yes |
| Contextual risk scoring | No | Yes |
| AI/ML prioritization | No | Only if benchmarked |
| Remediation planning | No | Yes |
| Compatibility analysis | No | Yes |
| Automated remediation | No | Controlled/future |
| Multi-ecosystem | No | Planned |
| Benchmark framework | Yes | Yes |

## 14. Innovation Strategy

SENTRYGRAPH should not claim that graph visualization itself is novel.

The intended differentiating progression is:

```text
Dependency Structure
        ↓
Graph Context
        ↓
Vulnerability Context
        ↓
Risk Context
        ↓
Prioritization
        ↓
Compatibility-aware Remediation
        ↓
Optimization
```

The strongest innovation claim must ultimately be supported by measurable improvement in decision quality.

## 15. Competitive Positioning

Existing SCA products establish the value of dependency inventory and vulnerability detection.

SENTRYGRAPH focuses on the reasoning layer:

- dependency-path context
- explainable prioritization
- compatibility-aware remediation
- benchmark-driven validation

Competitor claims must be evidence-based; no competitor should be described as inferior without support.

## 16. Benchmark Strategy

Every major claim maps to an experiment.

Example:

> "Graph context improves prioritization."

Compare:

```text
Severity-only baseline
        vs
Severity + package-context baseline
        vs
SENTRYGRAPH
```

using the same dataset/scenarios.

Potential metrics:

- precision@k
- recall@k
- ranking quality metrics
- remediation success rate
- compatibility failure rate
- analysis latency
- graph construction accuracy
- false-positive rate

Metrics are finalized when ground truth is defined.

## 17. Security Requirements

Analyzed projects are untrusted.

Required controls:

1. Do not execute arbitrary project code merely to inspect dependencies.
2. Validate archive paths.
3. Prevent path traversal.
4. Limit archive size and extracted file count.
5. Limit parser resource consumption.
6. Avoid logging secrets/environment files.
7. Separate analysis permissions from infrastructure permissions.
8. Sanitize API inputs.
9. Authenticate/authorize private project results.
10. Audit security-sensitive actions.

## 18. Error Handling

Explicitly represent:

- invalid project
- missing manifest
- missing lockfile
- unsupported lockfile version
- malformed lockfile
- package resolution ambiguity
- unavailable metadata
- vulnerability source failure
- analysis timeout
- resource limit exceeded
- internal processing failure

Errors must never silently become plausible-looking results.

## 19. Observability

Record:

- analysis lifecycle state
- parser failures
- graph statistics
- processing duration
- node/edge counts
- external-source failures
- benchmark results

Never log secrets or unnecessary project contents.

## 20. Success Criteria

### Foundation
Accurate dependency graph construction.

### Security intelligence
Reliable package/version matching with evidence.

### Prioritization
Measurable and defensible performance versus baselines.

### Remediation
Feasible remediation paths under dependency constraints.

### Explainability
Users can understand why a package was flagged and why an action was recommended.

### Scalability
Performance remains usable as graph size increases.

## 21. Product Constraints

The team shall not:

- claim AI superiority without an experiment
- claim better remediation without a benchmark
- claim vulnerability coverage without a defined dataset/source
- fabricate benchmark numbers
- hide unsupported inputs
- silently merge distinct package versions
- let later layers corrupt the canonical graph
- let the implementation agent redefine product requirements without architectural review

## 22. Engineering Workflow

For every major implementation task:

```text
1. Analyze existing architecture
2. Identify affected components
3. Propose implementation plan
4. Check plan against PS 182 + PRD
5. Implement
6. Run tests
7. Report:
   - changes
   - tests
   - outputs
   - failures
   - limitations
   - remaining work
```

Claude Opus 5 Extra is the implementation engineer. Product scope and architecture remain under the architect/product-lead review process.

## 23. Immediate Next Step

**M1 — Dependency Intelligence Engine**

`Real Node.js project → package-lock.json → accurate dependency tree → canonical graph → API → basic visualization`

No AI, vulnerability intelligence, or automated remediation is required for M1.
