import React, { useEffect, useState } from 'react'
import { Activity, BarChart3, Download, Users } from 'lucide-react'
import { api } from './api'
import { OpenCodeModal } from './components/OpenCodeModal'
import { BenchmarkPage } from './pages/BenchmarkPage'
import { CrossoverPage } from './pages/CrossoverPage'
import { ExportPage } from './pages/ExportPage'
import { StudioPage } from './pages/StudioPage'
import type { LLMStatusResponse, SessionAnalysis } from './types'

type Tab = 'studio' | 'benchmark' | 'crossover' | 'export'

export function App() {
  const [tab, setTab] = useState<Tab>('studio')
  const [llmStatus, setLlmStatus] = useState<LLMStatusResponse | null>(null)
  const [showLlmModal, setShowLlmModal] = useState(false)
  const [jumpSessionId, setJumpSessionId] = useState<string | null>(null)
  const [activeSession, setActiveSession] = useState<SessionAnalysis | null>(null)

  useEffect(() => {
    api.getLLMStatus(false).then(setLlmStatus).catch(() => {})
  }, [])

  const shortModel = llmStatus?.active_model?.replace('opencode/', '') ?? 'local-nlp'

  return (
    <div>
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
              <path d="M2 12h3l2-6 4 12 3-8 2 2h6" />
            </svg>
          </div>
          <div>
            <div>PauseGraph</div>
            <div style={{ fontSize: 10.5, fontWeight: 600, color: 'var(--muted)', letterSpacing: '0.02em', marginTop: -2 }}>
              Vocal-Hesitation &amp; Causal-Skip X-Ray
            </div>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="Primary">
          <button type="button" className={`nav-tab ${tab === 'studio' ? 'active' : ''}`} onClick={() => setTab('studio')}>
            <Activity size={15} /> Explain Studio
          </button>
          <button type="button" className={`nav-tab ${tab === 'benchmark' ? 'active' : ''}`} onClick={() => setTab('benchmark')}>
            <BarChart3 size={15} /> Benchmark Lab
          </button>
          <button type="button" className={`nav-tab ${tab === 'crossover' ? 'active' : ''}`} onClick={() => setTab('crossover')}>
            <Users size={15} /> Crossover Study
          </button>
          <button type="button" className={`nav-tab ${tab === 'export' ? 'active' : ''}`} onClick={() => setTab('export')}>
            <Download size={15} /> Export &amp; Demo
          </button>
        </nav>

        <button
          type="button"
          className="llm-pill"
          onClick={() => setShowLlmModal(true)}
          title="Configure zero-API-key OpenCode free model"
        >
          <span className={`llm-dot ${llmStatus?.cli_available ? '' : 'off'}`} />
          <span className="mono" style={{ fontSize: 11.5 }}>{shortModel}</span>
          <span style={{ opacity: 0.7 }}>&bull; Free</span>
        </button>
      </header>

      <main className="container">
        {tab === 'studio' && (
          <StudioPage
            initialSessionId={jumpSessionId}
            onConsumedInitialSession={() => setJumpSessionId(null)}
            onSessionChanged={setActiveSession}
          />
        )}
        {tab === 'benchmark' && <BenchmarkPage />}
        {tab === 'crossover' && (
          <CrossoverPage
            onOpenSession={(sid) => {
              setJumpSessionId(sid)
              setTab('studio')
            }}
          />
        )}
        {tab === 'export' && <ExportPage activeSession={activeSession} />}
      </main>

      {showLlmModal && llmStatus && (
        <OpenCodeModal
          status={llmStatus}
          onClose={() => setShowLlmModal(false)}
          onUpdated={setLlmStatus}
        />
      )}
    </div>
  )
}

export default App
