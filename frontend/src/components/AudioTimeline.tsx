import React, { useRef, useState } from 'react'
import { Pause, Play, Volume2 } from 'lucide-react'
import type { SessionAnalysis } from '../types'

interface Props {
  session: SessionAnalysis
  onJumpTime?: (t: number) => void
}

export const AudioTimeline: React.FC<Props> = ({ session }) => {
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)

  const dur = Math.max(0.5, session.dsp.duration_s || 1)
  const peaks = session.dsp.waveform_peaks.length > 0 ? session.dsp.waveform_peaks : [0.2]

  const seekTo = (t: number) => {
    const el = audioRef.current
    if (!el) return
    el.currentTime = Math.max(0, Math.min(dur, t))
    setCurrentTime(el.currentTime)
    el.play().catch(() => {})
    setPlaying(true)
  }

  const togglePlay = () => {
    const el = audioRef.current
    if (!el) return
    if (el.paused) {
      el.play().catch(() => {})
      setPlaying(true)
    } else {
      el.pause()
      setPlaying(false)
    }
  }

  const spikes = session.dsp.silences.filter((s) => s.is_mid_clause_spike)

  // Map each stall spike to the single closest preceding word index so it never renders twice
  const spikeByWordIdx = new Map<number, (typeof spikes)[number]>()
  spikes.forEach((s) => {
    let bestIdx = -1
    let bestDelta = 1e9
    session.words.forEach((w, idx) => {
      if (w.end <= s.start + 0.25) {
        const delta = Math.abs(s.start - w.end)
        if (delta < bestDelta) {
          bestDelta = delta
          bestIdx = idx
        }
      }
    })
    if (bestIdx >= 0 && !spikeByWordIdx.has(bestIdx)) {
      spikeByWordIdx.set(bestIdx, s)
    }
  })

  return (
    <div className="card" style={{ marginTop: 0 }}>
      <div className="card-title">
        <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Volume2 size={16} color="#4338ca" />
          Acoustic Waveform, Mid-Clause Stall Markers &amp; Word Timeline
        </span>
        <span className="mono" style={{ fontSize: 12, color: 'var(--muted)' }}>
          {currentTime.toFixed(1)}s / {dur.toFixed(1)}s &bull; Baseline {session.dsp.baseline_wpm.toFixed(0)} WPM &bull; Pause {session.dsp.baseline_pause_s.toFixed(2)}s
        </span>
      </div>

      <audio
        ref={audioRef}
        src={session.audio_url}
        preload="metadata"
        onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
        onEnded={() => setPlaying(false)}
        onPause={() => setPlaying(false)}
        onPlay={() => setPlaying(true)}
      />

      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 12 }}>
        <button className="btn btn-primary btn-sm" onClick={togglePlay} type="button">
          {playing ? <Pause size={14} /> : <Play size={14} />}
          {playing ? 'Pause' : 'Play Full Audio'}
        </button>

        {/* Waveform + Pause Spike Overlay */}
        <div
          style={{
            position: 'relative',
            flex: 1,
            height: 68,
            background: '#f8fafc',
            border: '1px solid var(--border)',
            borderRadius: 9,
            cursor: 'pointer',
            overflow: 'hidden',
          }}
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect()
            const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width))
            seekTo(ratio * dur)
          }}
        >
          {/* Red mid-clause stall regions */}
          {spikes.map((s, i) => (
            <div
              key={i}
              title={`Mid-clause stall: ${s.duration.toFixed(2)}s (${s.before_word} ... ${s.after_word})`}
              style={{
                position: 'absolute',
                left: `${(s.start / dur) * 100}%`,
                width: `${Math.max(1.0, (s.duration / dur) * 100)}%`,
                top: 0,
                bottom: 0,
                background: 'rgba(220, 38, 38, 0.22)',
                borderLeft: '1.5px solid #dc2626',
                borderRight: '1.5px solid #dc2626',
              }}
            />
          ))}

          {/* Waveform bars */}
          <svg viewBox="0 0 160 60" preserveAspectRatio="none" style={{ width: '100%', height: '100%', display: 'block' }}>
            {peaks.map((p, idx) => {
              const h = Math.max(2, p * 48)
              const tPos = (idx / peaks.length) * dur
              const active = tPos <= currentTime
              return (
                <rect
                  key={idx}
                  x={idx * (160 / peaks.length) + 0.15}
                  y={30 - h / 2}
                  width={Math.max(0.5, 160 / peaks.length - 0.3)}
                  height={h}
                  rx={0.4}
                  fill={active ? '#4338ca' : '#94a3b8'}
                  opacity={active ? 0.92 : 0.65}
                />
              )
            })}
          </svg>

          {/* Playhead */}
          <div
            style={{
              position: 'absolute',
              left: `${(currentTime / dur) * 100}%`,
              top: 0,
              bottom: 0,
              width: 2,
              background: '#0f172a',
              pointerEvents: 'none',
            }}
          />
        </div>
      </div>

      {/* Clickable Word Transcript with Inline Stall Tags */}
      <div className="transcript-box" style={{ maxHeight: 290 }}>
        {session.words.map((w, idx) => {
          const isActive = currentTime >= w.start && currentTime <= w.end
          const lowTok = w.word.toLowerCase().replace(/[^a-z]/g, '')
          const isFiller = ['uh', 'um', 'er', 'erm', 'hmm', 'uhh', 'umm'].includes(lowTok)
          const stallAfter = spikeByWordIdx.get(idx)
          return (
            <React.Fragment key={idx}>
              <span
                className={`word-chip ${isActive ? 'active-word' : ''} ${isFiller ? 'filler-word' : ''}`}
                title={`${w.start.toFixed(2)}s - ${w.end.toFixed(2)}s`}
                onClick={() => seekTo(w.start)}
              >
                {w.word}
              </span>{' '}
              {stallAfter && (
                <span
                  className="pause-tag"
                  style={{ cursor: 'pointer' }}
                  onClick={() => seekTo(Math.max(0, stallAfter.start - 0.8))}
                  title="Click to jump to this hesitation pause"
                >
                  ⏸ {stallAfter.duration.toFixed(1)}s
                </span>
              )}
            </React.Fragment>
          )
        })}
      </div>
    </div>
  )
}
