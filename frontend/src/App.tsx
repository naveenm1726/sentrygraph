import { useCallback, useMemo, useState } from 'react'

import { ApiError, analyze, type AnalysisResponse } from './api'
import { DependencyGraphView } from './DependencyGraphView'

type Status = 'idle' | 'loading' | 'ready' | 'error'

function MetricCard({ label, value }: { label: string; value: number | null }) {
  return (
    <div className="metric-card">
      <div className="metric-value">{value ?? '—'}</div>
      <div className="metric-label">{label}</div>
    </div>
  )
}

export function App() {
  const [packageJson, setPackageJson] = useState<File | null>(null)
  const [packageLock, setPackageLock] = useState<File | null>(null)
  const [status, setStatus] = useState<Status>('idle')
  const [error, setError] = useState<{ code: string; message: string } | null>(null)
  const [result, setResult] = useState<AnalysisResponse | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const loadDemoFixture = useCallback(async () => {
    setError(null)
    const load = async (name: string): Promise<File> => {
      const response = await fetch(`/demo-fixture/${name}`)
      if (!response.ok) throw new Error(`could not load ${name}`)
      return new File([await response.blob()], name, { type: 'application/json' })
    }
    try {
      const [manifest, lock] = await Promise.all([
        load('package.json'),
        load('package-lock.json'),
      ])
      setPackageJson(manifest)
      setPackageLock(lock)
    } catch {
      setError({ code: 'fixture_error', message: 'Could not load the bundled demo fixture.' })
      setStatus('error')
    }
  }, [])

  const runAnalysis = useCallback(async () => {
    if (!packageJson || !packageLock) return
    setStatus('loading')
    setError(null)
    setResult(null)
    setSelectedId(null)
    try {
      const response = await analyze(packageJson, packageLock)
      setResult(response)
      setStatus('ready')
    } catch (caught) {
      const apiError =
        caught instanceof ApiError
          ? { code: caught.code, message: caught.message }
          : { code: 'network_error', message: 'Could not reach the SENTRYGRAPH backend.' }
      setError(apiError)
      setStatus('error')
    }
  }, [packageJson, packageLock])

  const selected = useMemo(
    () => result?.graph.nodes.find((node) => node.id === selectedId) ?? null,
    [result, selectedId],
  )

  const selectedEdges = useMemo(() => {
    if (!result || !selectedId) return { incoming: [], outgoing: [] }
    return {
      incoming: result.graph.edges.filter((e) => e.target === selectedId),
      outgoing: result.graph.edges.filter((e) => e.source === selectedId),
    }
  }, [result, selectedId])

  const nameById = useMemo(() => {
    const map = new Map<string, string>()
    result?.graph.nodes.forEach((n) => map.set(n.id, `${n.name}@${n.version ?? '?'}`))
    return map
  }, [result])

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>SENTRYGRAPH</h1>
          <p className="tagline">
            Software supply-chain dependency analysis · M1 Dependency Intelligence Engine
          </p>
        </div>
        {result && (
          <div className="header-meta">
            <span>lockfileVersion {result.lockfile_version}</span>
            <span>{result.timings.total_ms.toFixed(1)} ms</span>
          </div>
        )}
      </header>

      <section className="panel analyze-panel">
        <h2>Analyze Project</h2>
        <p className="hint">
          Select a project&apos;s <code>package.json</code> and <code>package-lock.json</code>.
          Files are parsed only — no code is executed, nothing is installed, and no network
          request is made to any registry.
        </p>
        <div className="inputs">
          <label>
            <span>package.json</span>
            <input
              type="file"
              accept=".json,application/json"
              data-testid="package-json-input"
              onChange={(e) => setPackageJson(e.target.files?.[0] ?? null)}
            />
          </label>
          <label>
            <span>package-lock.json</span>
            <input
              type="file"
              accept=".json,application/json"
              data-testid="package-lock-input"
              onChange={(e) => setPackageLock(e.target.files?.[0] ?? null)}
            />
          </label>
          <button
            type="button"
            className="primary"
            data-testid="analyze-button"
            disabled={!packageJson || !packageLock || status === 'loading'}
            onClick={() => void runAnalysis()}
          >
            {status === 'loading' ? 'Analyzing…' : 'Analyze'}
          </button>
          <button type="button" data-testid="load-demo" onClick={() => void loadDemoFixture()}>
            Load demo fixture
          </button>
        </div>
        {(packageJson || packageLock) && (
          <p className="hint selected-files" data-testid="selected-files">
            Selected: {packageJson?.name ?? '—'} · {packageLock?.name ?? '—'}
          </p>
        )}

        {status === 'loading' && (
          <div className="notice loading" data-testid="loading">
            Reconstructing the dependency graph…
          </div>
        )}
        {status === 'error' && error && (
          <div className="notice error" data-testid="error">
            <strong>{error.code}</strong>
            <span>{error.message}</span>
          </div>
        )}
        {result && result.warnings.length > 0 && (
          <div className="notice warning">
            {result.warnings.length} warning(s):
            <ul>
              {result.warnings.slice(0, 5).map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {result && (
        <>
          <section className="metrics" data-testid="metrics">
            <MetricCard label="Package instances" value={result.metrics.instance_count} />
            <MetricCard label="Unique identities" value={result.metrics.identity_count} />
            <MetricCard label="Dependency edges" value={result.metrics.edge_count} />
            <MetricCard label="Direct" value={result.metrics.direct_count} />
            <MetricCard label="Transitive" value={result.metrics.transitive_count} />
            <MetricCard label="Max depth" value={result.metrics.max_depth} />
            <MetricCard label="Duplicated versions" value={result.metrics.duplicate_version_count} />
            <MetricCard label="Cycles" value={result.metrics.cycle_count} />
          </section>
          <p className="footnote">
            Direct and transitive are overlapping sets — a package can be both, so they do not
            sum to the instance count.
          </p>

          <section className="workspace">
            <div className="panel graph-panel">
              <h2>Dependency Graph</h2>
              <DependencyGraphView
                nodes={result.graph.nodes}
                edges={result.graph.edges}
                onSelect={setSelectedId}
              />
            </div>

            <aside className="panel detail-panel" data-testid="detail-panel">
              <h2>Package Detail</h2>
              {!selected && <p className="hint">Select a node in the graph to inspect it.</p>}
              {selected && (
                <dl className="detail">
                  <dt>Name</dt>
                  <dd data-testid="detail-name">{selected.name}</dd>
                  <dt>Version</dt>
                  <dd>{selected.version ?? '—'}</dd>
                  <dt>Kind</dt>
                  <dd>{selected.kind === 'project' ? 'Project root' : 'Package instance'}</dd>
                  <dt>Install path</dt>
                  <dd className="mono">{selected.install_path ?? '—'}</dd>
                  <dt>Context</dt>
                  <dd>
                    {[
                      selected.is_direct ? 'direct' : null,
                      selected.is_transitive ? 'transitive' : null,
                      selected.dev ? 'dev' : null,
                      selected.optional ? 'optional' : null,
                      selected.peer ? 'peer' : null,
                    ]
                      .filter(Boolean)
                      .join(', ') || '—'}
                  </dd>
                  <dt>Depth</dt>
                  <dd>{selected.depth ?? '—'}</dd>
                  <dt>License</dt>
                  <dd>{selected.license_id ?? 'unknown'}</dd>
                  {selected.deprecated && (
                    <>
                      <dt>Deprecated</dt>
                      <dd>{selected.deprecated}</dd>
                    </>
                  )}
                  {selected.has_install_script && (
                    <>
                      <dt>Install script</dt>
                      <dd>yes</dd>
                    </>
                  )}
                  {selected.platform_conditional && (
                    <>
                      <dt>Platform</dt>
                      <dd>conditional (not installed everywhere)</dd>
                    </>
                  )}
                  <dt>Instance id</dt>
                  <dd className="mono small">{selected.id}</dd>
                </dl>
              )}

              {selected && (
                <>
                  <h3>Required by ({selectedEdges.incoming.length})</h3>
                  <ul className="edge-list">
                    {selectedEdges.incoming.slice(0, 25).map((edge) => (
                      <li key={edge.id}>
                        <span className="mono">{nameById.get(edge.source) ?? edge.source}</span>
                        <span className="range">
                          {edge.declared_name} {edge.declared_range || '*'} · {edge.scope}
                        </span>
                        {edge.alias_requested_name && (
                          <span className="alias">
                            alias: {edge.alias_requested_name} → {edge.alias_resolved_name}
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                  <h3>Depends on ({selectedEdges.outgoing.length})</h3>
                  <ul className="edge-list">
                    {selectedEdges.outgoing.slice(0, 25).map((edge) => (
                      <li key={edge.id}>
                        <span className="mono">{nameById.get(edge.target) ?? edge.target}</span>
                        <span className="range">
                          {edge.declared_name} {edge.declared_range || '*'} · {edge.scope}
                        </span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </aside>
          </section>
        </>
      )}
    </div>
  )
}
