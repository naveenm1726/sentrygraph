/** Backend client. All graph data comes from the API - nothing is embedded here. */

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://127.0.0.1:8000'

export interface GraphNode {
  id: string
  kind: 'project' | 'package_instance'
  name: string
  version: string | null
  install_path: string | null
  depth: number | null
  is_direct: boolean
  is_transitive: boolean
  dev: boolean
  optional: boolean
  peer: boolean
  deprecated: string | null
  license_id: string | null
  has_install_script: boolean | null
  platform_conditional: boolean
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  declared_name: string
  declared_range: string
  scope: string
  alias_requested_name: string | null
  alias_resolved_name: string | null
}

export interface Metrics {
  instance_count: number | null
  identity_count: number | null
  edge_count: number | null
  distinct_package_names: number | null
  duplicate_version_count: number | null
  max_depth: number | null
  cycle_count: number | null
  direct_count: number | null
  transitive_count: number | null
  both_direct_and_transitive_count: number | null
}

export interface AnalysisResponse {
  analysis_id: string
  status: string
  lockfile_version: number
  project: {
    node_id: string
    name: string | null
    version: string | null
    ecosystem: string
    declared_dependency_count: number
  }
  graph: {
    schema_version: string
    ecosystem: string
    nodes: GraphNode[]
    edges: GraphEdge[]
  }
  metrics: Metrics
  timings: {
    parse_ms: number
    resolve_ms: number
    metrics_ms: number
    total_ms: number
  }
  warnings: string[]
  errors: { code: string; message: string; detail: Record<string, unknown> }[]
}

export class ApiError extends Error {
  readonly code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

export async function analyze(
  packageJson: File,
  packageLockJson: File,
): Promise<AnalysisResponse> {
  const body = new FormData()
  body.append('package_json', packageJson, 'package.json')
  body.append('package_lock_json', packageLockJson, 'package-lock.json')

  const response = await fetch(`${API_BASE}/api/v1/analyze`, { method: 'POST', body })
  const payload: unknown = await response.json().catch(() => null)

  if (!response.ok) {
    const errors = (payload as { errors?: { code: string; message: string }[] } | null)?.errors
    if (errors && errors.length > 0) {
      throw new ApiError(errors[0].code, errors[0].message)
    }
    throw new ApiError('http_error', `Request failed with status ${response.status}`)
  }
  return payload as AnalysisResponse
}
