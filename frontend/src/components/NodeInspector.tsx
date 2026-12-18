import React, { useEffect, useState } from 'react'
import { Headphones, Sparkles, Volume2 } from 'lucide-react'
import { api } from '../api'
import type { DrillPromptResponse, NodeAlignment, SessionAnalysis } from '../types'

interface Props {
  session: SessionAnalysis
  node: NodeAlignment | null
  onRetryClick: () => void
}

const BADGE_CLASS = {
  fluent_covered: 'badge badge-green',
  fluent_skip: 'badge badge-amber',
  acoustic_stumble: 'badge badge-red',
  unmentioned: 'badge badge-slate',
} as const

const LABEL_TEXT = {
  fluent_covered: 'Fluent & Covered',
  fluent_skip: 'Fluent Skip / Hand-Wave',
  acoustic_stumble: 'Acoustic Stumble',
  unmentioned: 'Unreached',
} as const

export const NodeInspector: React.FC<Props> = ({ session, node, onRetryClick }) => {
  const [drill, setDrill] = useState<DrillPromptResponse | null>(null)
  const [loadingDrill, setLoadingDrill] = useState(false)

  useEffect(() => {
    setDrill(null)
    if (!node) return
    api.getDrill(session.id, node.node_id, false).then(setDrill).catch(() => {})
  }, [session.id, node?.node_id])

  const enrichWithOpenCode = async () => {
    if (!node) return
    setLoadingDrill(true)
    try {
      const d = await api.getDrill(session.id, node.node_id, true)
      setDrill(d)
    } finally {
      setLoadingDrill(false)
    }
  }

  if (!node) {
    return (
      <div className="card">
        <div className="card-title">Node Inspector &amp; 3-Second Audio Replay</div>
        <p style={{ fontSize: 13.5, color: 'var(--muted)', margin: 0 }}>
          Click any node on the Causal DAG to inspect its vocal pace, mid-clause pause spikes, exact 3-second audio replay, and targeted 30-second repair drill.
        </p>
      </div>
    )
  }

  const clipUrl =
    node.clip_start_s != null && node.clip_end_s != null
      ? `/api/sessions/${session.id}/clip?start=${node.clip_start_s}&end=${node.clip_end_s}`
      : null

  return (
    <div className="card">
      <div className="card-title" style={{ alignItems: 'flex-start' }}>
        <div>
          <span className={BADGE_CLASS[node.status]} style={{ marginBottom: 6 }}>
            {LABEL_TEXT[node.status]}
          </span>
          <div style={{ fontSize: 16, fontWeight: 800, marginTop: 4 }}>{node.label}</div>
        </div>
      </div>

      <p style={{ fontSize: 13, color: 'var(--muted)', margin: '0 0 12px', lineHeight: 1.45 }}>
        {node.reason}
      </p>

      {/* Metrics row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, marginBottom: 12 }}>
        <div style={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 9, padding: '8px 10px' }}>
          <div style={{ fontSize: 10.5, fontWeight: 700, color: 'var(--muted)' }}>LOCAL WPM</div>
          <div className="mono" style={{ fontSize: 15, fontWeight: 700 }}>
            {node.local_wpm ? `${Math.round(node.local_wpm)}` : '—'}
          </div>
          <div style={{ fontSize: 10.5, color: 'var(--muted)' }}>
            {node.wpm_ratio ? `${Math.round(node.wpm_ratio * 100)}% of base` : 'not spoken'}
          </div>
        </div>
        <div style={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 9, padding: '8px 10px' }}>
          <div style={{ fontSize: 10.5, fontWeight: 700, color: 'var(--muted)' }}>MAX PAUSE</div>
          <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: node.max_pause_s >= 0.65 ? 'var(--red)' : 'var(--text)' }}>
            {node.max_pause_s.toFixed(2)}s
          </div>
          <div style={{ fontSize: 10.5, color: 'var(--muted)' }}>mid-clause</div>
        </div>
        <div style={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 9, padding: '8px 10px' }}>
          <div style={{ fontSize: 10.5, fontWeight: 700, color: 'var(--muted)' }}>TERMS HIT</div>
          <div className="mono" style={{ fontSize: 15, fontWeight: 700 }}>
            {node.matched_terms.length}
          </div>
          <div style={{ fontSize: 10.5, color: 'var(--muted)' }}>
            {(node.coverage_score * 100).toFixed(0)}% cov
          </div>
        </div>
      </div>

      {/* Clickable 3-Second Audio Replay */}
      {clipUrl && (
        <div
          style={{
            background: node.status === 'acoustic_stumble' ? 'var(--red-bg)' : 'var(--surface-alt)',
            border: `1px solid ${node.status === 'acoustic_stumble' ? 'var(--red-border)' : 'var(--border)'}`,
            borderRadius: 10,
            padding: '10px 12px',
            marginBottom: 12,
          }}
        >
          <div style={{ fontSize: 12, fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
            <Headphones size={14} />
            Voice Mirror Clip ({node.clip_start_s?.toFixed(1)}s – {node.clip_end_s?.toFixed(1)}s)
          </div>
          <audio key={clipUrl} controls src={clipUrl} style={{ width: '100%', height: 34 }} />
          {node.transcript_excerpt && (
            <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 6, fontStyle: 'italic' }}>
              “...{node.transcript_excerpt}...”
            </div>
          )}
        </div>
      )}

      {/* Targeted 30-second Repair Drill */}
      <div
        style={{
          background: 'var(--primary-soft)',
          border: '1px solid #c7d2fe',
          borderRadius: 10,
          padding: '11px 12px',
          marginBottom: 12,
        }}
      >
        <div style={{ fontSize: 12, fontWeight: 800, color: 'var(--primary)', marginBottom: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>30-Second Micro-Repair Drill</span>
          <button
            className="btn btn-sm"
            style={{ padding: '3px 7px', fontSize: 11 }}
            onClick={enrichWithOpenCode}
            disabled={loadingDrill}
            type="button"
          >
            <Sparkles size={11} />
            {loadingDrill ? 'Coaching...' : 'OpenCode Coach'}
          </button>
        </div>
        <div style={{ fontSize: 13.5, fontWeight: 600, color: '#1e1b4b', marginBottom: 5 }}>
          {drill?.drill_prompt ?? node.drill_prompt}
        </div>
        {drill?.coaching_tip && (
          <div style={{ fontSize: 12, color: '#3730a3' }}>
            {drill.coaching_tip}
          </div>
        )}
        {drill?.source && (
          <div className="mono" style={{ fontSize: 10.5, color: '#6366f1', marginTop: 5 }}>
            source: {drill.source}
          </div>
        )}
      </div>

      <button className="btn btn-primary" style={{ width: '100%' }} onClick={onRetryClick} type="button">
        <Volume2 size={15} />
        Re-Record Attempt 2 to Fix This Gap
      </button>
    </div>
  )
}
