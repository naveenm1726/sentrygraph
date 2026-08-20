# ADR-0001 — Package Identity and Package Instance Model

- **Status:** Accepted (ratified by architecture review, 2026-08-20)
- **Supersedes:** the initial audit's proposal of a single `(ecosystem, name, version)` node identity
- **Related:** ADR-0002, ADR-0004, ADR-0008

## Context

MVP section 5 requires that node identity distinguish different resolved
versions of the same package, and PRD section 21 forbids silently merging
distinct package versions.

The initial audit proposed using `(ecosystem, name, version)` as the sole graph
node identity. Architectural review rejected that as insufficient.

The evidence: in a real lockfile measured during the audit, `debug@2.6.9` was
installed at **four distinct paths** (`node_modules/express/node_modules/debug`,
`.../body-parser/...`, `.../finalhandler/...`, `.../send/...`) alongside a
hoisted `debug@4.4.3`. A single-level identity collapses those four into one
node, discarding which dependent reaches which installed copy. npm can also
install the same name and version at different paths for different peer
resolution contexts.

That discarded information is precisely what answers the product's central
question — "where does a risky package enter the project?" (PRD section 3).

## Decision

Adopt a **two-level model**.

**`PackageIdentity`** = `(ecosystem, normalized name, resolved version)`.
Used for aggregation and analytics. Not a graph node.

**`PackageInstance`** = package identity + installation path + resolution
context (depth, parent path, peer-installed flag, peer resolutions where
stated) + scope flags + source + inert metadata.
**Graph nodes are `PackageInstance`s.**

`instance_id = "{ecosystem}:{name}@{version}#{install_path}"`.

Two instances are **never** collapsed merely because they share a
`PackageIdentity`. Identity-level questions are answered by a derived
aggregation view (`identity_key -> [instance_id, ...]`), never by collapsing the
graph.

Name normalization is Unicode NFC with **no case folding**: legacy npm packages
with uppercase names are distinct entities and lowercasing would merge them.
Names containing control characters, bidirectional-override characters or path
separators are rejected.

Aliases do not affect identity. `"aliased-lodash": "npm:lodash@^4.17.21"` has
identity `npm:lodash@4.18.1`; the alias belongs on the edge (ADR-0002).

`is_direct` is **derived**, not stored — see ADR-0013.

## Consequences

- The graph faithfully represents npm's actual installed tree.
- Node counts are higher than an identity-collapsed graph would report; the UI
  must state which level it is counting at.
- M2+ can attribute a vulnerability to specific installation contexts rather
  than to a package in the abstract.
- Full peer-resolution-set reconstruction is **not** implemented in M1. The
  `peer_resolutions` field exists so adding it later is not a schema break. This
  limitation is recorded in `docs/limitations.md`.

## Alternatives considered

- **Identity-only nodes.** Rejected: loses installation context, and the audit
  measured four real instances that would have been merged.
- **Install-path-only nodes with no identity concept.** Rejected: makes every
  identity-level question ("all copies of lodash 4.18.1") an expensive scan and
  provides no natural aggregation key for M2 vulnerability matching.
