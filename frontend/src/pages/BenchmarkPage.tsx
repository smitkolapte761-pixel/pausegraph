import React, { useEffect, useState } from 'react'
import { BarChart3, Info } from 'lucide-react'
import { api } from '../api'

export const BenchmarkPage: React.FC = () => {
  const [data, setData] = useState<any>(null)
  const [filter, setFilter] = useState<string>('all')

  useEffect(() => {
    api.getBenchmarks().then(setData).catch(() => {})
  }, [])

  if (!data) return <div className="card">Loading benchmark suite...</div>

  const pg = data.results?.pausegraph
  const kw = data.results?.keyword_baseline
  const manifest: any[] = data.manifest || []
  const filtered = filter === 'all' ? manifest : manifest.filter((m) => m.category === filter)
  const liftPp = pg && kw ? ((pg.macro_f1 - kw.macro_f1) * 100).toFixed(1) : '—'

  return (
    <div>
      <div className="disclosure-banner">
        <Info size={16} />
        <span>
          <strong>Data Transparency:</strong> {data.data_label}. Every clip is processed end-to-end through the real <code>faster-whisper</code> + RMS DSP + Causal DAG pipeline (zero hardcoded predictions).
        </span>
      </div>

      <div className="kpi-grid">
        <div className="kpi">
          <div className="kpi-label">PauseGraph Macro-F1</div>
          <div className="kpi-value mono" style={{ color: pg?.macro_f1 >= 0.8 ? 'var(--green)' : 'var(--primary)' }}>
            {pg ? pg.macro_f1.toFixed(3) : '—'}
          </div>
          <div className="kpi-sub">target ≥ 0.800 ({pg?.count ?? 0} labeled nodes)</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Keyword-Only Baseline</div>
          <div className="kpi-value mono" style={{ color: 'var(--muted)' }}>
            {kw ? kw.macro_f1.toFixed(3) : '—'}
          </div>
          <div className="kpi-sub">blind to vocal hesitation</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Macro-F1 Lift</div>
          <div className="kpi-value mono" style={{ color: 'var(--green)' }}>
            {liftPp !== '—' ? `+${liftPp} pp` : '—'}
          </div>
          <div className="kpi-sub">gain from acoustic DSP</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Node Accuracy</div>
          <div className="kpi-value mono">{pg ? `${(pg.accuracy * 100).toFixed(1)}%` : '—'}</div>
          <div className="kpi-sub">{data.clip_count} audio clips</div>
        </div>
      </div>

      {data.chart_available && (
        <div className="card" style={{ marginBottom: 18 }}>
          <div className="card-title">
            <span style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
              <BarChart3 size={16} color="#4338ca" />
              PauseGraph vs. Transcript-Only Baseline &amp; Confusion Matrix
            </span>
          </div>
          <img src="/api/benchmarks/chart" alt="Benchmark F1 and Confusion Matrix" style={{ width: '100%', maxHeight: 420, objectFit: 'contain', display: 'block', margin: '0 auto' }} />
        </div>
      )}

      <div className="card">
        <div className="card-title">
          <span>30 Benchmark Spoken Audio Clips ({filtered.length} shown)</span>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {['all', 'fluent', 'acoustic_stumble', 'fluent_skip', 'mixed'].map((cat) => (
              <button
                key={cat}
                type="button"
                className={`btn btn-sm ${filter === cat ? 'btn-primary' : ''}`}
                onClick={() => setFilter(cat)}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>
        <div style={{ overflowX: 'auto' }}>
          <table>
            <thead>
              <tr>
                <th>Clip</th>
                <th>Topic</th>
                <th>Category</th>
                <th>Voice</th>
                <th>Ground Truth</th>
                <th>Play Audio</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((clip) => (
                <tr key={clip.clip_id}>
                  <td className="mono" style={{ fontWeight: 700 }}>{clip.clip_id}</td>
                  <td>{clip.topic_id}</td>
                  <td>
                    <span className={`badge ${clip.category === 'fluent' ? 'badge-green' : clip.category === 'acoustic_stumble' ? 'badge-red' : 'badge-amber'}`}>
                      {clip.category}
                    </span>
                  </td>
                  <td style={{ fontSize: 12, color: 'var(--muted)' }}>{clip.voice}</td>
                  <td style={{ fontSize: 12, color: 'var(--muted)' }}>{clip.notes}</td>
                  <td>
                    <audio controls preload="none" src={`/api/benchmarks/audio/${clip.filename}`} style={{ height: 30, width: 210 }} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
