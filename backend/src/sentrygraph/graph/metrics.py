"""Graph metrics. Every value is derived from the graph; nothing is invented.

All traversals are cycle-safe: npm graphs can contain cycles and a naive walk
would not terminate.
"""

from __future__ import annotations

from collections import deque

from sentrygraph.domain import DependencyGraph, GraphMetrics

__all__ = ["compute_metrics"]


def _max_depth_and_reachable(graph: DependencyGraph) -> tuple[int, set[str]]:
    """Breadth-first shortest-path depth from the project root (cycle-safe)."""
    adjacency: dict[str, list[str]] = {}
    for edge in graph.edges:
        adjacency.setdefault(edge.source_id, []).append(edge.target_id)

    root = graph.project.node_id
    seen: set[str] = {root}
    reachable: set[str] = set()
    queue: deque[tuple[str, int]] = deque([(root, 0)])
    max_depth = 0

    while queue:
        node_id, depth = queue.popleft()
        if node_id != root:
            reachable.add(node_id)
            max_depth = max(max_depth, depth)
        for target in adjacency.get(node_id, ()):
            if target not in seen:
                seen.add(target)
                queue.append((target, depth + 1))

    return max_depth, reachable


def _count_cycles(graph: DependencyGraph) -> int:
    """Count back edges found by an iterative depth-first search."""
    adjacency: dict[str, list[str]] = {}
    for edge in graph.edges:
        adjacency.setdefault(edge.source_id, []).append(edge.target_id)

    white, grey, black = 0, 1, 2
    colour: dict[str, int] = {}
    back_edges = 0

    nodes = [graph.project.node_id, *(item.instance_id for item in graph.instances)]
    for start in nodes:
        if colour.get(start, white) != white:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        colour[start] = grey
        while stack:
            node_id, index = stack.pop()
            children = adjacency.get(node_id, ())
            if index < len(children):
                stack.append((node_id, index + 1))
                child = children[index]
                child_colour = colour.get(child, white)
                if child_colour == grey:
                    back_edges += 1
                elif child_colour == white:
                    colour[child] = grey
                    stack.append((child, 0))
            else:
                colour[node_id] = black

    return back_edges


def compute_metrics(graph: DependencyGraph) -> GraphMetrics:
    """Derive every metric from the graph itself."""
    root = graph.project.node_id

    direct = {edge.target_id for edge in graph.edges if edge.source_id == root}
    transitive = {edge.target_id for edge in graph.edges if edge.source_id != root}

    identities = {item.identity.identity_key for item in graph.instances}
    names_to_versions: dict[str, set[str]] = {}
    for item in graph.instances:
        names_to_versions.setdefault(item.identity.name, set()).add(item.identity.version)

    max_depth, _ = _max_depth_and_reachable(graph)

    return GraphMetrics(
        instance_count=len(graph.instances),
        edge_count=len(graph.edges),
        identity_count=len(identities),
        distinct_package_names=len(names_to_versions),
        duplicate_version_count=sum(
            1 for versions in names_to_versions.values() if len(versions) > 1
        ),
        max_depth=max_depth,
        cycle_count=_count_cycles(graph),
        direct_count=len(direct),
        transitive_count=len(transitive),
        both_direct_and_transitive_count=len(direct & transitive),
    )
