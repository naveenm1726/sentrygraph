import cytoscape from 'cytoscape'
import { useEffect, useRef } from 'react'

import type { GraphEdge, GraphNode } from './api'

interface Props {
  nodes: GraphNode[]
  edges: GraphEdge[]
  onSelect: (nodeId: string | null) => void
}

/**
 * Cytoscape rendering of the graph returned by the backend.
 *
 * Labels are set through Cytoscape's data model, which renders them as canvas
 * text -- package metadata is never interpreted as HTML.
 */
export function DependencyGraphView({ nodes, edges, onSelect }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const cyRef = useRef<cytoscape.Core | null>(null)

  useEffect(() => {
    if (!containerRef.current) return

    const cy = cytoscape({
      container: containerRef.current,
      elements: [
        ...nodes.map((node) => ({
          data: {
            id: node.id,
            label:
              node.kind === 'project'
                ? `${node.name}${node.version ? ` ${node.version}` : ''}`
                : `${node.name}@${node.version ?? '?'}`,
            kind: node.kind,
            direct: node.is_direct ? 'yes' : 'no',
            dev: node.dev ? 'yes' : 'no',
          },
        })),
        ...edges.map((edge) => ({
          data: { id: edge.id, source: edge.source, target: edge.target, scope: edge.scope },
        })),
      ],
      style: [
        {
          selector: 'node',
          style: {
            'background-color': '#3b82f6',
            label: 'data(label)',
            color: '#e5e7eb',
            'font-size': '9px',
            'text-valign': 'bottom',
            'text-margin-y': 4,
            width: 18,
            height: 18,
            'text-wrap': 'none',
          },
        },
        {
          selector: 'node[kind = "project"]',
          style: {
            'background-color': '#f59e0b',
            shape: 'diamond',
            width: 46,
            height: 46,
            'font-size': '14px',
            'font-weight': 'bold',
            'border-width': 3,
            'border-color': '#fbbf24',
          },
        },
        {
          selector: 'node[direct = "yes"]',
          style: { 'background-color': '#22c55e', width: 26, height: 26, 'font-size': '11px' },
        },
        { selector: 'node[dev = "yes"]', style: { 'background-color': '#a855f7' } },
        {
          selector: 'node:selected',
          style: { 'border-width': 4, 'border-color': '#f43f5e', 'font-size': '13px' },
        },
        {
          selector: 'edge',
          style: {
            width: 1,
            'line-color': '#475569',
            'target-arrow-color': '#475569',
            'target-arrow-shape': 'triangle',
            'arrow-scale': 0.6,
            'curve-style': 'bezier',
            opacity: 0.55,
          },
        },
        { selector: 'edge[scope = "dev"]', style: { 'line-color': '#7c3aed' } },
        {
          selector: 'edge:selected',
          style: { 'line-color': '#f43f5e', 'target-arrow-color': '#f43f5e', opacity: 1, width: 2 },
        },
      ],
      layout: {
        name: 'breadthfirst',
        roots: nodes.filter((n) => n.kind === 'project').map((n) => n.id),
        directed: true,
        padding: 30,
        spacingFactor: 1.1,
        avoidOverlap: true,
      },
      minZoom: 0.05,
      maxZoom: 4,
      wheelSensitivity: 0.2,
    })

    cy.on('tap', 'node', (event) => onSelect(event.target.id() as string))
    cy.on('tap', (event) => {
      if (event.target === cy) onSelect(null)
    })

    cyRef.current = cy
    return () => {
      cy.destroy()
      cyRef.current = null
    }
  }, [nodes, edges, onSelect])

  return (
    <div className="graph-wrapper">
      <div className="graph-toolbar">
        <button type="button" onClick={() => cyRef.current?.fit(undefined, 30)}>
          Fit
        </button>
        <button type="button" onClick={() => cyRef.current?.zoom(cyRef.current.zoom() * 1.3)}>
          Zoom in
        </button>
        <button type="button" onClick={() => cyRef.current?.zoom(cyRef.current.zoom() / 1.3)}>
          Zoom out
        </button>
        <span className="legend">
          <i className="dot project" /> project
          <i className="dot direct" /> direct
          <i className="dot transitive" /> transitive
          <i className="dot dev" /> dev
        </span>
      </div>
      <div className="graph-canvas" ref={containerRef} data-testid="graph-canvas" />
    </div>
  )
}
