import React, { useState } from 'react'
import { CheckCircle2, Cpu, RefreshCw, X, Zap } from 'lucide-react'
import { api } from '../api'
import type { LLMStatusResponse } from '../types'

interface Props {
  status: LLMStatusResponse
  onClose: () => void
  onUpdated: (next: LLMStatusResponse) => void
}

export const OpenCodeModal: React.FC<Props> = ({ status, onClose, onUpdated }) => {
  const [busy, setBusy] = useState(false)
  const [probeMsg, setProbeMsg] = useState<string | null>(null)

  const pickModel = async (modelId: string) => {
    setBusy(true)
    try {
      await api.setLLMModel(modelId)
      const fresh = await api.getLLMStatus(false)
      onUpdated(fresh)
    } finally {
      setBusy(false)
    }
  }

  const refreshModels = async () => {
    setBusy(true)
    try {
      const fresh = await api.getLLMStatus(true)
      onUpdated(fresh)
    } finally {
      setBusy(false)
    }
  }

  const runProbe = async () => {
    setBusy(true)
    setProbeMsg('Running live OpenCode probe...')
    try {
      const res = await api.probeLLM()
      if (res.ok) {
        setProbeMsg(`Connected! ${res.model_used} replied: "${res.reply}"`)
      } else {
        setProbeMsg(`Fallback active (${res.fallback}): ${res.error}`)
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 9 }}>
            <Cpu size={20} color="#4338ca" />
            <h2 style={{ margin: 0, fontSize: 18 }}>OpenCode Free-Model Provider</h2>
          </div>
          <button className="btn btn-sm" onClick={onClose} type="button">
            <X size={15} />
          </button>
        </div>

        <div className="disclosure-banner">
          <CheckCircle2 size={16} />
          <span>
            <strong>Zero API Keys Required:</strong> Routes through your local <code>opencode</code> CLI free-tier gateway with automatic fallback chain and offline deterministic NLP safety.
          </span>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 14 }}>
          <button className="btn btn-sm" onClick={refreshModels} disabled={busy} type="button">
            <RefreshCw size={13} /> Refresh Free Models
          </button>
          <button className="btn btn-primary btn-sm" onClick={runProbe} disabled={busy} type="button">
            <Zap size={13} /> Test Live Connection
          </button>
        </div>

        {probeMsg && (
          <div style={{ padding: '8px 12px', borderRadius: 8, background: 'var(--surface-alt)', border: '1px solid var(--border)', fontSize: 12.5, marginBottom: 14 }}>
            {probeMsg}
          </div>
        )}

        <div className="label">Available Free Models ({status.available_free_models.length})</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {status.available_free_models.map((m) => {
            const active = m.id === status.active_model
            return (
              <button
                key={m.id}
                type="button"
                className={`topic-item ${active ? 'active' : ''}`}
                style={{ marginBottom: 0 }}
                disabled={busy}
                onClick={() => pickModel(m.id)}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontWeight: 700, fontSize: 13.5 }}>{m.name}</span>
                  {active ? (
                    <span className="badge badge-green">Active</span>
                  ) : (
                    <span className="badge badge-slate">Free</span>
                  )}
                </div>
                <div className="mono" style={{ fontSize: 11.5, color: 'var(--primary)', marginTop: 2 }}>
                  {m.id}
                </div>
                {m.description && (
                  <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 3 }}>
                    {m.description}
                  </div>
                )}
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}
