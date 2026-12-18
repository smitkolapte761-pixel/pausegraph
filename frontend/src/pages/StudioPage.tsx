import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, FileUp, GitBranch, History, Plus, Sparkles, X } from 'lucide-react'
import { api } from '../api'
import { AudioTimeline } from '../components/AudioTimeline'
import { ConceptDAG } from '../components/ConceptDAG'
import { DiffView } from '../components/DiffView'
import { MicRecorder } from '../components/MicRecorder'
import { NodeInspector } from '../components/NodeInspector'
import type { SessionAnalysis, SessionDiff, SessionSummary, Topic } from '../types'

interface Props {
  initialSessionId?: string | null
  onConsumedInitialSession?: () => void
  onSessionChanged?: (s: SessionAnalysis | null) => void
}

export const StudioPage: React.FC<Props> = ({
  initialSessionId,
  onConsumedInitialSession,
  onSessionChanged,
}) => {
  const [topics, setTopics] = useState<Topic[]>([])
  const [selectedTopic, setSelectedTopic] = useState<Topic | null>(null)
  const [sessions, setSessions] = useState<SessionSummary[]>([])
  const [activeSession, setActiveSession] = useState<SessionAnalysis | null>(null)
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [diff, setDiff] = useState<SessionDiff | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showNewTopic, setShowNewTopic] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [newDomain, setNewDomain] = useState('Computer Science')
  const [newNotes, setNewNotes] = useState('')
  const [useOpencode, setUseOpencode] = useState(true)
  const [creatingTopic, setCreatingTopic] = useState(false)
  const [retryMode, setRetryMode] = useState(false)
  const [showQuiz, setShowQuiz] = useState(false)

  const loadTopics = async () => {
    const list = await api.listTopics()
    setTopics(list)
    if (!selectedTopic && list.length > 0) {
      setSelectedTopic(list[0])
    }
  }

  const loadSessions = async (topicId?: string) => {
    const list = await api.listSessions(topicId)
    setSessions(list)
  }

  useEffect(() => {
    loadTopics().catch((e) => setError(String(e)))
    loadSessions().catch(() => {})
  }, [])

  useEffect(() => {
    if (!initialSessionId) return
    openSession(initialSessionId).then(() => {
      onConsumedInitialSession?.()
    })
  }, [initialSessionId])

  const openSession = async (sessionId: string) => {
    setError(null)
    try {
      const ses = await api.getSession(sessionId)
      setActiveSession(ses)
      onSessionChanged?.(ses)
      const topic = topics.find((t) => t.id === ses.topic_id) || (await api.getTopic(ses.topic_id))
      setSelectedTopic(topic)
      // Automatically focus the first Red or Amber node for immediate 3-second audio replay
      const firstFlagged =
        ses.node_alignments.find((n) => n.status === 'acoustic_stumble') ||
        ses.node_alignments.find((n) => n.status === 'fluent_skip') ||
        ses.node_alignments[0]
      setSelectedNodeId(firstFlagged?.node_id ?? null)
      if (ses.parent_session_id) {
        const d = await api.getDiff(ses.parent_session_id, ses.id).catch(() => null)
        setDiff(d)
      } else {
        setDiff(null)
      }
      setRetryMode(false)
    } catch (e) {
      setError(String(e))
    }
  }

  const handleAnalyzeAudio = async (file: File, speakerLabel: string, attemptNumber: number) => {
    if (!selectedTopic) return
    setBusy(true)
    setError(null)
    try {
      const form = new FormData()
      form.append('topic_id', selectedTopic.id)
      form.append('speaker_label', speakerLabel)
      form.append('attempt_number', String(attemptNumber))
      if (activeSession && (retryMode || attemptNumber > 1)) {
        form.append('parent_session_id', activeSession.id)
      }
      form.append('file', file)
      const result = await api.analyzeAudio(form)
      setActiveSession(result)
      onSessionChanged?.(result)
      await loadSessions()
      const firstFlagged =
        result.node_alignments.find((n) => n.status === 'acoustic_stumble') ||
        result.node_alignments.find((n) => n.status === 'fluent_skip') ||
        result.node_alignments[0]
      setSelectedNodeId(firstFlagged?.node_id ?? null)
      if (result.parent_session_id) {
        const d = await api.getDiff(result.parent_session_id, result.id).catch(() => null)
        setDiff(d)
      } else {
        setDiff(null)
      }
      setRetryMode(false)
    } catch (e: any) {
      setError(e?.message || 'Audio analysis failed')
    } finally {
      setBusy(false)
    }
  }

  const handleCreateTopic = async (e: React.FormEvent) => {
    e.preventDefault()
    setCreatingTopic(true)
    setError(null)
    try {
      const created = await api.createTopic({
        title: newTitle,
        domain: newDomain,
        summary_notes: newNotes,
        use_opencode: useOpencode,
      })
      setTopics((prev) => [created, ...prev])
      setSelectedTopic(created)
      setActiveSession(null)
      setDiff(null)
      setShowNewTopic(false)
      setNewTitle('')
      setNewNotes('')
    } catch (err: any) {
      setError(err?.message || 'Could not create topic')
    } finally {
      setCreatingTopic(false)
    }
  }

  const handlePdfUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setCreatingTopic(true)
    setError(null)
    try {
      const form = new FormData()
      form.append('title', newTitle || file.name.replace(/\.(pdf|txt|md)$/i, ''))
      form.append('domain', newDomain)
      form.append('use_opencode', String(useOpencode))
      form.append('file', file)
      const created = await api.uploadTopicFile(form)
      setTopics((prev) => [created, ...prev])
      setSelectedTopic(created)
      setShowNewTopic(false)
      setNewTitle('')
      setNewNotes('')
    } catch (err: any) {
      setError(err?.message || 'Document upload failed')
    } finally {
      setCreatingTopic(false)
      e.target.value = ''
    }
  }

  const selectedAlignment =
    activeSession?.node_alignments.find((n) => n.node_id === selectedNodeId) ?? null

  const stepState = !selectedTopic ? 1 : !activeSession ? 2 : diff ? 4 : 3

  return (
    <div>
      {/* 4-Step Pipeline Bar */}
      <div className="stepper">
        {[
          { n: 1, label: 'Topic & Causal DAG' },
          { n: 2, label: 'Explain Out Loud' },
          { n: 3, label: 'X-Ray & 3s Replay' },
          { n: 4, label: 'Repair & Diff' },
        ].map((s) => (
          <div
            key={s.n}
            className={`step-pill ${stepState > s.n ? 'done' : stepState === s.n ? 'current' : ''}`}
          >
            <span className="step-num">{stepState > s.n ? '✓' : s.n}</span>
            <span>{s.label}</span>
          </div>
        ))}
      </div>

      {error && (
        <div
          style={{
            marginBottom: 14,
            padding: '10px 14px',
            borderRadius: 10,
            background: 'var(--red-bg)',
            border: '1px solid var(--red-border)',
            color: 'var(--red)',
            fontSize: 13,
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}
        >
          <AlertTriangle size={16} />
          <span>{error}</span>
        </div>
      )}

      <div className="studio-grid">
        {/* Left Sidebar: Topics + Recent Sessions */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="card">
            <div className="card-title">
              <span>1. Study Topics ({topics.length})</span>
              <button className="btn btn-primary btn-sm" onClick={() => setShowNewTopic(true)} type="button">
                <Plus size={13} /> New
              </button>
            </div>
            {topics.map((t) => (
              <button
                key={t.id}
                type="button"
                className={`topic-item ${selectedTopic?.id === t.id ? 'active' : ''}`}
                onClick={() => {
                  setSelectedTopic(t)
                  if (activeSession?.topic_id !== t.id) {
                    setActiveSession(null)
                    setDiff(null)
                    setSelectedNodeId(null)
                    onSessionChanged?.(null)
                  }
                }}
              >
                <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--text)' }}>{t.title}</div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4, fontSize: 11.5, color: 'var(--muted)' }}>
                  <span>{t.domain}</span>
                  <span className="mono">{t.nodes.length} nodes &bull; {t.dag_source}</span>
                </div>
              </button>
            ))}
          </div>

          <div className="card">
            <div className="card-title">
              <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <History size={15} /> Recent Sessions ({sessions.length})
              </span>
            </div>
            {sessions.length === 0 ? (
              <p style={{ fontSize: 12.5, color: 'var(--muted)', margin: 0 }}>
                No analyzed recordings yet. Record or upload an explanation to populate your X-Ray history.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 7, maxHeight: 330, overflowY: 'auto' }}>
                {sessions.slice(0, 14).map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    className={`topic-item ${activeSession?.id === s.id ? 'active' : ''}`}
                    style={{ marginBottom: 0, padding: '8px 10px' }}
                    onClick={() => openSession(s.id)}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5, fontWeight: 700 }}>
                      <span>{s.topic_title}</span>
                      <span className="mono" style={{ color: s.readiness_score >= 80 ? 'var(--green)' : s.readiness_score >= 55 ? 'var(--amber)' : 'var(--red)' }}>
                        {s.readiness_score.toFixed(0)}
                      </span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 3, fontSize: 11, color: 'var(--muted)' }}>
                      <span>
                        {s.speaker_label} · #{s.attempt_number} {s.is_synthetic ? '(syn)' : ''}
                      </span>
                      <span className="mono">
                        {s.green_count}G / {s.amber_count}A / {s.red_count}R
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Main Workspace */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {selectedTopic && (
            <div className="card" style={{ padding: '14px 18px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <h1 style={{ margin: 0, fontSize: 20, fontWeight: 800, letterSpacing: '-0.02em' }}>
                      {selectedTopic.title}
                    </h1>
                    <span className="badge badge-indigo">{selectedTopic.domain}</span>
                    {activeSession?.is_synthetic && (
                      <span className="badge badge-amber">Synthetic Fixture Audio</span>
                    )}
                  </div>
                  <p style={{ margin: '4px 0 0', fontSize: 13, color: 'var(--muted)' }}>
                    {selectedTopic.nodes.length} causal concepts &bull; {selectedTopic.edges.length} directed bridges &bull; Click any flagged node after analysis to hear the exact 3-second stumble clip.
                  </p>
                </div>
                {selectedTopic.transfer_quiz.length > 0 && (
                  <button className="btn btn-sm" onClick={() => setShowQuiz((v) => !v)} type="button">
                    {showQuiz ? 'Hide Viva Quiz' : `Transfer Quiz (${selectedTopic.transfer_quiz.length})`}
                  </button>
                )}
              </div>

              {showQuiz && (
                <div style={{ marginTop: 12, borderTop: '1px solid var(--border)', paddingTop: 12, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 10 }}>
                  {selectedTopic.transfer_quiz.map((q, i) => (
                    <div key={q.id} style={{ background: 'var(--surface-alt)', border: '1px solid var(--border)', borderRadius: 9, padding: '9px 11px', fontSize: 12.5 }}>
                      <div style={{ fontWeight: 700, marginBottom: 4 }}>Q{i + 1}. {q.question}</div>
                      <div style={{ color: 'var(--muted)' }}><strong>Key:</strong> {q.answer_hint}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* KPI Strip when session active */}
          {activeSession && (
            <div className="kpi-grid" style={{ marginBottom: 0 }}>
              <div className="kpi">
                <div className="kpi-label">Readiness Score</div>
                <div className="kpi-value mono" style={{ color: activeSession.readiness_score >= 80 ? 'var(--green)' : activeSession.readiness_score >= 55 ? 'var(--amber)' : 'var(--red)' }}>
                  {activeSession.readiness_score.toFixed(1)}
                </div>
                <div className="kpi-sub">out of 100 (Attempt #{activeSession.attempt_number})</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Fluent Covered</div>
                <div className="kpi-value mono" style={{ color: 'var(--green)' }}>{activeSession.green_count}</div>
                <div className="kpi-sub">smooth + bridge intact</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Fluent Skips</div>
                <div className="kpi-value mono" style={{ color: 'var(--amber)' }}>{activeSession.amber_count}</div>
                <div className="kpi-sub">hand-waved causal links</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Vocal Stumbles</div>
                <div className="kpi-value mono" style={{ color: 'var(--red)' }}>{activeSession.red_count}</div>
                <div className="kpi-sub">pause spikes / WPM drops</div>
              </div>
              <div className="kpi">
                <div className="kpi-label">Speaker Baseline</div>
                <div className="kpi-value mono">{activeSession.dsp.baseline_wpm.toFixed(0)}</div>
                <div className="kpi-sub">WPM &bull; {activeSession.dsp.baseline_pause_s.toFixed(2)}s gap</div>
              </div>
            </div>
          )}

          {/* Warnings */}
          {activeSession && activeSession.warnings.length > 0 && (
            <div style={{ padding: '9px 13px', borderRadius: 10, background: 'var(--amber-bg)', border: '1px solid var(--amber-border)', color: '#92400e', fontSize: 12.5 }}>
              {activeSession.warnings.join(' · ')}
            </div>
          )}

          {/* Recorder */}
          {selectedTopic && (!activeSession || retryMode) && (
            <MicRecorder
              busy={busy}
              onSubmitAudio={handleAnalyzeAudio}
              defaultAttempt={retryMode && activeSession ? activeSession.attempt_number + 1 : 1}
              parentSessionId={retryMode && activeSession ? activeSession.id : null}
            />
          )}

          {/* Interactive DAG (Full Width) + Inspector / Timeline */}
          {selectedTopic && (
            <>
              <div className="card">
                <div className="card-title">
                  <span style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                    <GitBranch size={16} color="#4338ca" />
                    Causal Concept Dependency X-Ray
                  </span>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    <span className="badge badge-green">Fluent</span>
                    <span className="badge badge-amber">Skip</span>
                    <span className="badge badge-red">Stumble</span>
                    <span className="badge badge-slate">Unreached</span>
                  </div>
                </div>
                <ConceptDAG
                  nodes={selectedTopic.nodes}
                  edges={selectedTopic.edges}
                  nodeAlignments={activeSession?.node_alignments}
                  edgeAlignments={activeSession?.edge_alignments}
                  selectedNodeId={selectedNodeId}
                  onSelectNode={setSelectedNodeId}
                />
                {activeSession && (
                  <div style={{ marginTop: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12, color: 'var(--muted)' }}>
                    <span>Whisper model: <code className="mono">{activeSession.whisper_model}</code> &bull; SNR: <code className="mono">{activeSession.dsp.snr_db.toFixed(1)} dB</code></span>
                    <button
                      className="btn btn-sm"
                      type="button"
                      onClick={() => setRetryMode((v) => !v)}
                    >
                      {retryMode ? 'Cancel Retry' : '+ Record New Attempt'}
                    </button>
                  </div>
                )}
              </div>

              {activeSession ? (
                <div className="xray-grid" style={{ alignItems: 'stretch' }}>
                  <AudioTimeline session={activeSession} />
                  <NodeInspector
                    session={activeSession}
                    node={selectedAlignment}
                    onRetryClick={() => setRetryMode(true)}
                  />
                </div>
              ) : (
                <div className="card">
                  <div className="card-title">Target Concept Checklist (M1 Ready)</div>
                  <p style={{ fontSize: 12.5, color: 'var(--muted)', margin: '0 0 10px' }}>
                    Record or upload a spoken explanation to score these causal steps automatically:
                  </p>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 8 }}>
                    {selectedTopic.nodes.map((n, i) => (
                      <div key={n.id} style={{ display: 'flex', gap: 9, alignItems: 'flex-start', padding: '7px 9px', borderRadius: 8, background: 'var(--surface-alt)', border: '1px solid var(--border)', fontSize: 12.5 }}>
                        <CheckCircle2 size={15} color="#94a3b8" style={{ flexShrink: 0, marginTop: 2 }} />
                        <div>
                          <div style={{ fontWeight: 700 }}>{i + 1}. {n.label}</div>
                          <div style={{ color: 'var(--muted)' }}>{n.short_desc}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}

          {/* Attempt 1 vs Attempt 2 Diff */}
          {diff && <DiffView diff={diff} />}
        </div>
      </div>

      {/* Create Custom Topic Modal */}
      {showNewTopic && (
        <div className="modal-backdrop" onClick={() => setShowNewTopic(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Create Custom Topic &amp; Causal DAG</h2>
              <button className="btn btn-sm" onClick={() => setShowNewTopic(false)} type="button">
                <X size={15} />
              </button>
            </div>
            <form onSubmit={handleCreateTopic} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: 10 }}>
                <div>
                  <label className="label">Topic Title</label>
                  <input className="input" required value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="e.g. Raft Consensus Algorithm" />
                </div>
                <div>
                  <label className="label">Domain</label>
                  <input className="input" value={newDomain} onChange={(e) => setNewDomain(e.target.value)} />
                </div>
              </div>
              <div>
                <label className="label">Paste Study Notes (300–1,500 words)</label>
                <textarea className="textarea" style={{ minHeight: 140 }} required value={newNotes} onChange={(e) => setNewNotes(e.target.value)} placeholder="Paste lecture notes or textbook explanation..." />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
                <input type="checkbox" checked={useOpencode} onChange={(e) => setUseOpencode(e.target.checked)} />
                <Sparkles size={14} color="#4338ca" />
                Use <strong>OpenCode Free Model</strong> (auto-falls back to local NLP offline)
              </label>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <label className="btn btn-sm" style={{ cursor: 'pointer' }}>
                  <FileUp size={14} /> Or Upload .PDF / .MD / .TXT
                  <input type="file" accept=".pdf,.txt,.md" hidden onChange={handlePdfUpload} />
                </label>
                <button className="btn btn-primary" type="submit" disabled={creatingTopic}>
                  {creatingTopic ? 'Extracting DAG...' : 'Build Causal DAG'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
