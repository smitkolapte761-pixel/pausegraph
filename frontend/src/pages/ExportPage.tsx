import React, { useEffect, useState } from 'react'
import { CheckCircle2, Download, Film, FileJson, FileText } from 'lucide-react'
import { api } from '../api'
import type { SessionAnalysis } from '../types'

interface Props {
  activeSession: SessionAnalysis | null
}

export const ExportPage: React.FC<Props> = ({ activeSession }) => {
  const [overview, setOverview] = useState<any>(null)

  useEffect(() => {
    api.getExportOverview().then(setOverview).catch(() => {})
  }, [])

  const milestones = [
    { id: 'M1 · W2', title: 'Browser mic recorder, local word-timestamp Whisper transcriber, speaker baseline WPM/pause DSP & concept checklist', done: true },
    { id: 'M2 · W4', title: 'Speaker-normalized hesitation detector aligned onto visual causal DAG + 30-clip real-audio F1 benchmark', done: Boolean(overview?.benchmark_available) },
    { id: 'M3 · W6', title: 'Balanced A/B crossover study runner + 5 made-up persona audio runs (transparently labeled) & accuracy/UI fixes', done: Boolean(overview?.crossover_available) },
    { id: 'M4 · W8', title: 'v1.0 release with clickable 3-second audio-stumble replay, exports, README, and narrated 2-minute MP4 demo video', done: Boolean(overview?.demo_video_available) },
  ]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-title">
          <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Film size={17} color="#4338ca" />
            Narrated 2-Minute Demo Video (Milestone 4)
          </span>
          {overview?.demo_video_available && (
            <a className="btn btn-primary btn-sm" href={overview.demo_video_url} download="pausegraph_demo_2min.mp4">
              <Download size={13} /> Download MP4 ({overview.demo_video_size_mb} MB)
            </a>
          )}
        </div>
        {overview?.demo_video_available ? (
          <video controls src={overview.demo_video_url} style={{ width: '100%', maxHeight: 480, borderRadius: 12, background: '#0f172a' }} />
        ) : (
          <p style={{ fontSize: 13.5, color: 'var(--muted)', margin: 0 }}>
            Demo video has not been rendered yet. Run <code>python backend/scripts/record_demo_video.py</code>.
          </p>
        )}
      </div>

      <div className="xray-grid">
        <div className="card">
          <div className="card-title">Export Session Readiness Report</div>
          {activeSession ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <p style={{ fontSize: 13, color: 'var(--muted)', margin: 0 }}>
                Selected session: <strong>{activeSession.topic_title}</strong> ({activeSession.id}, Attempt #{activeSession.attempt_number}, Score {activeSession.readiness_score.toFixed(1)}/100).
              </p>
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <a className="btn btn-primary" href={`/api/exports/session/${activeSession.id}/markdown`}>
                  <FileText size={15} /> Download Markdown
                </a>
                <a className="btn" href={`/api/exports/session/${activeSession.id}/json`} target="_blank" rel="noreferrer">
                  <FileJson size={15} /> Open JSON
                </a>
                <button className="btn" type="button" onClick={() => window.print()}>
                  Print / Save PDF
                </button>
              </div>
            </div>
          ) : (
            <p style={{ fontSize: 13, color: 'var(--muted)', margin: 0 }}>
              Open any session in <strong>Explain Studio</strong> first to export its readiness report.
            </p>
          )}
        </div>

        <div className="card">
          <div className="card-title">Milestone Completion Tracker (W2–W8)</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 9 }}>
            {milestones.map((m) => (
              <div key={m.id} style={{ display: 'flex', gap: 10, alignItems: 'flex-start', padding: '9px 11px', borderRadius: 10, background: m.done ? 'var(--green-bg)' : 'var(--surface-alt)', border: `1px solid ${m.done ? 'var(--green-border)' : 'var(--border)'}` }}>
                <CheckCircle2 size={16} color={m.done ? '#059669' : '#94a3b8'} style={{ flexShrink: 0, marginTop: 2 }} />
                <div style={{ fontSize: 12.5 }}>
                  <strong style={{ marginRight: 6 }}>{m.id}:</strong>
                  <span>{m.title}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
