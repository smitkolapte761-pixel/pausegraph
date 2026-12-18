import React, { useEffect, useState } from 'react'
import { ExternalLink, Info, Plus, Users } from 'lucide-react'
import { api } from '../api'

interface Props {
  onOpenSession: (sessionId: string) => void
}

export const CrossoverPage: React.FC<Props> = ({ onOpenSession }) => {
  const [data, setData] = useState<any>(null)
  const [showForm, setShowForm] = useState(false)
  const [pid, setPid] = useState('L01')
  const [name, setName] = useState('Live Participant 1')
  const [quizBefore, setQuizBefore] = useState(50)
  const [quizAfter, setQuizAfter] = useState(83.3)
  const [gaps, setGaps] = useState(2)
  const [notes, setNotes] = useState('')

  const load = () => api.getStudies().then(setData).catch(() => {})
  useEffect(() => {
    load()
  }, [])

  const submitLiveRun = async (e: React.FormEvent) => {
    e.preventDefault()
    await api.addStudyRun({
      participant_id: pid,
      display_name: name,
      topic_before_id: 'bplus_trees',
      topic_after_id: 'tcp_congestion',
      quiz_before_score: Number(quizBefore),
      quiz_after_score: Number(quizAfter),
      gaps_caught_after: Number(gaps),
      attempt1_readiness: 0,
      attempt2_readiness: 0,
      notes,
      is_synthetic: false,
    })
    setShowForm(false)
    load()
  }

  if (!data) return <div className="card">Loading crossover study...</div>
  const s = data.summary

  return (
    <div>
      <div className="disclosure-banner">
        <Info size={16} />
        <span>
          <strong>Data Transparency:</strong> {data.data_label}
        </span>
      </div>

      <div className="kpi-grid">
        <div className="kpi">
          <div className="kpi-label">Quiz Before (Notes Only)</div>
          <div className="kpi-value mono">{s.mean_quiz_before.toFixed(1)}%</div>
          <div className="kpi-sub">mean across {s.count} runs</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Quiz After (PauseGraph)</div>
          <div className="kpi-value mono" style={{ color: 'var(--green)' }}>{s.mean_quiz_after.toFixed(1)}%</div>
          <div className="kpi-sub">targeted gap repair</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Mean Lift</div>
          <div className="kpi-value mono" style={{ color: 'var(--primary)' }}>+{s.mean_quiz_lift_pp.toFixed(1)} pp</div>
          <div className="kpi-sub">target ≥ +20.0 pp</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Hidden Gaps Caught</div>
          <div className="kpi-value mono">{s.mean_gaps_caught.toFixed(1)}</div>
          <div className="kpi-sub">per participant</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Readiness A1 → A2</div>
          <div className="kpi-value mono" style={{ fontSize: 21 }}>
            {s.mean_readiness_before.toFixed(0)} → {s.mean_readiness_after.toFixed(0)}
          </div>
          <div className="kpi-sub">{s.synthetic_count} synthetic · {s.live_count} live</div>
        </div>
      </div>

      {data.chart_available && (
        <div className="card" style={{ marginBottom: 18 }}>
          <div className="card-title">
            <span style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
              <Users size={16} color="#4338ca" />
              Balanced A/B Crossover Results (B+ Trees ↔ TCP Congestion Control)
            </span>
          </div>
          <img src="/api/studies/chart" alt="Crossover Lift Chart" style={{ width: '100%', maxHeight: 400, objectFit: 'contain', display: 'block', margin: '0 auto' }} />
        </div>
      )}

      <div className="card">
        <div className="card-title">
          <span>Participant Crossover Runs ({data.runs.length})</span>
          <button className="btn btn-primary btn-sm" type="button" onClick={() => setShowForm((v) => !v)}>
            <Plus size={13} /> Log Live Participant
          </button>
        </div>

        {showForm && (
          <form onSubmit={submitLiveRun} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 10, padding: 12, borderRadius: 10, background: 'var(--surface-alt)', border: '1px solid var(--border)', marginBottom: 14 }}>
            <input className="input" value={pid} onChange={(e) => setPid(e.target.value)} placeholder="ID (L01)" required />
            <input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="Label" required />
            <input className="input" type="number" step="0.1" value={quizBefore} onChange={(e) => setQuizBefore(Number(e.target.value))} placeholder="Before %" required />
            <input className="input" type="number" step="0.1" value={quizAfter} onChange={(e) => setQuizAfter(Number(e.target.value))} placeholder="After %" required />
            <input className="input" type="number" value={gaps} onChange={(e) => setGaps(Number(e.target.value))} placeholder="Gaps caught" required />
            <input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Notes / issue spotted" />
            <button className="btn btn-primary" type="submit">Save Live Run</button>
          </form>
        )}

        <div style={{ overflowX: 'auto' }}>
          <table>
            <thead>
              <tr>
                <th>Participant</th>
                <th>Order (Before → After)</th>
                <th>Quiz Before</th>
                <th>Quiz After</th>
                <th>Readiness A1 → A2</th>
                <th>Gaps</th>
                <th>Source</th>
                <th>Inspect</th>
              </tr>
            </thead>
            <tbody>
              {data.runs.map((r: any) => (
                <tr key={r.participant_id}>
                  <td>
                    <div style={{ fontWeight: 700 }}>{r.display_name}</div>
                    <div className="mono" style={{ fontSize: 11, color: 'var(--muted)' }}>{r.participant_id}</div>
                  </td>
                  <td style={{ fontSize: 12 }}>{r.topic_before_id} → {r.topic_after_id}</td>
                  <td className="mono">{r.quiz_before_score.toFixed(1)}%</td>
                  <td className="mono" style={{ color: 'var(--green)', fontWeight: 700 }}>{r.quiz_after_score.toFixed(1)}%</td>
                  <td className="mono">{r.attempt1_readiness.toFixed(0)} → {r.attempt2_readiness.toFixed(0)}</td>
                  <td className="mono">{r.gaps_caught_after}</td>
                  <td>
                    <span className={`badge ${r.is_synthetic ? 'badge-amber' : 'badge-green'}`}>
                      {r.is_synthetic ? 'Synthetic' : 'Live'}
                    </span>
                  </td>
                  <td>
                    {r.session_after_id ? (
                      <button className="btn btn-sm" type="button" onClick={() => onOpenSession(r.session_after_id)}>
                        <ExternalLink size={12} /> Open A2
                      </button>
                    ) : (
                      '—'
                    )}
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
