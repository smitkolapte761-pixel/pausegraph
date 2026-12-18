import React from 'react'
import { ArrowRight, CheckCircle2, TrendingUp } from 'lucide-react'
import type { SessionDiff } from '../types'

interface Props {
  diff: SessionDiff
}

const BADGE_MAP = {
  fluent_covered: { cls: 'badge badge-green', text: 'Green' },
  fluent_skip: { cls: 'badge badge-amber', text: 'Amber Skip' },
  acoustic_stumble: { cls: 'badge badge-red', text: 'Red Stumble' },
  unmentioned: { cls: 'badge badge-slate', text: 'Slate' },
} as const

export const DiffView: React.FC<Props> = ({ diff }) => {
  return (
    <div className="card" style={{ marginTop: 18 }}>
      <div className="card-title">
        <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <TrendingUp size={16} color="#059669" />
          Attempt 1 vs. Attempt 2 Diff
        </span>
        <span className="badge badge-green">
          {diff.readiness_delta >= 0 ? '+' : ''}
          {diff.readiness_delta.toFixed(1)} pts readiness &bull; {diff.resolved_gaps} gaps resolved
        </span>
      </div>

      <div className="kpi-grid" style={{ marginBottom: 12 }}>
        <div className="kpi">
          <div className="kpi-label">Before (Attempt 1)</div>
          <div className="kpi-value mono">{diff.readiness_before.toFixed(1)}</div>
        </div>
        <div className="kpi">
          <div className="kpi-label">After (Attempt 2)</div>
          <div className="kpi-value mono" style={{ color: 'var(--green)' }}>
            {diff.readiness_after.toFixed(1)}
          </div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Gaps Resolved</div>
          <div className="kpi-value mono" style={{ color: 'var(--primary)' }}>
            {diff.resolved_gaps}
          </div>
        </div>
        <div className="kpi">
          <div className="kpi-label">Remaining Gaps</div>
          <div className="kpi-value mono">{diff.remaining_gaps}</div>
        </div>
      </div>

      <table>
        <thead>
          <tr>
            <th>Concept Node</th>
            <th>Attempt 1</th>
            <th />
            <th>Attempt 2</th>
            <th>Pause Delta</th>
            <th>Outcome</th>
          </tr>
        </thead>
        <tbody>
          {diff.node_diffs.map((item) => (
            <tr key={item.node_id}>
              <td style={{ fontWeight: 600 }}>{item.label}</td>
              <td>
                <span className={BADGE_MAP[item.before_status].cls}>{BADGE_MAP[item.before_status].text}</span>
              </td>
              <td style={{ width: 28, color: 'var(--muted)' }}>
                <ArrowRight size={14} />
              </td>
              <td>
                <span className={BADGE_MAP[item.after_status].cls}>{BADGE_MAP[item.after_status].text}</span>
              </td>
              <td className="mono" style={{ fontSize: 12, color: item.pause_delta_s < 0 ? 'var(--green)' : 'var(--muted)' }}>
                {item.pause_delta_s > 0 ? '+' : ''}
                {item.pause_delta_s.toFixed(2)}s
              </td>
              <td>
                {item.improved ? (
                  <span className="badge badge-green">
                    <CheckCircle2 size={12} /> Improved
                  </span>
                ) : item.regressed ? (
                  <span className="badge badge-red">Regressed</span>
                ) : (
                  <span className="badge badge-slate">Unchanged</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
