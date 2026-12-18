import React, { useEffect, useRef, useState } from 'react'
import { Loader2, Mic, Square, Upload } from 'lucide-react'

interface Props {
  onSubmitAudio: (file: File, speakerLabel: string, attemptNumber: number) => Promise<void>
  busy: boolean
  defaultAttempt?: number
  parentSessionId?: string | null
}

export const MicRecorder: React.FC<Props> = ({
  onSubmitAudio,
  busy,
  defaultAttempt = 1,
  parentSessionId,
}) => {
  const [recording, setRecording] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [level, setLevel] = useState(0)
  const [speaker, setSpeaker] = useState('Local Speaker')
  const [attempt, setAttempt] = useState(defaultAttempt)
  const [error, setError] = useState<string | null>(null)
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null)

  const mediaRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<BlobPart[]>([])
  const timerRef = useRef<number | null>(null)
  const rafRef = useRef<number | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    setAttempt(defaultAttempt)
  }, [defaultAttempt])

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current)
      if (rafRef.current) cancelAnimationFrame(rafRef.current)
      if (audioCtxRef.current) audioCtxRef.current.close().catch(() => {})
    }
  }, [])

  const startMic = async () => {
    setError(null)
    setRecordedBlob(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mr = new MediaRecorder(stream)
      chunksRef.current = []
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }
      mr.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' })
        setRecordedBlob(blob)
        stream.getTracks().forEach((t) => t.stop())
      }
      mediaRef.current = mr
      mr.start(250)
      setRecording(true)
      setElapsed(0)

      const startedAt = Date.now()
      timerRef.current = window.setInterval(() => {
        setElapsed((Date.now() - startedAt) / 1000)
      }, 150)

      const ctx = new AudioContext()
      audioCtxRef.current = ctx
      const src = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 256
      src.connect(analyser)
      const buf = new Uint8Array(analyser.frequencyBinCount)
      const tick = () => {
        analyser.getByteTimeDomainData(buf)
        let sum = 0
        for (let i = 0; i < buf.length; i++) {
          const v = (buf[i] - 128) / 128
          sum += v * v
        }
        setLevel(Math.min(100, Math.sqrt(sum / buf.length) * 320))
        rafRef.current = requestAnimationFrame(tick)
      }
      tick()
    } catch {
      setError('Microphone permission denied or unavailable. You can upload a .wav/.mp3/.webm audio file instead.')
    }
  }

  const stopMic = () => {
    mediaRef.current?.stop()
    setRecording(false)
    if (timerRef.current) window.clearInterval(timerRef.current)
    if (rafRef.current) cancelAnimationFrame(rafRef.current)
    setLevel(0)
  }

  const analyzeRecorded = async () => {
    if (!recordedBlob) return
    const file = new File([recordedBlob], `recording_attempt${attempt}.webm`, { type: recordedBlob.type })
    await onSubmitAudio(file, speaker, attempt)
    setRecordedBlob(null)
  }

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError(null)
    await onSubmitAudio(file, speaker, attempt)
    e.target.value = ''
  }

  return (
    <div className="card">
      <div className="card-title">
        <span>2. Explain Out Loud (No Notes)</span>
        <span className="badge badge-indigo">
          {parentSessionId ? `Retry · Attempt #${attempt}` : `Attempt #${attempt}`}
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 120px', gap: 10, marginBottom: 12 }}>
        <div>
          <label className="label">Speaker Label</label>
          <input className="input" value={speaker} onChange={(e) => setSpeaker(e.target.value)} />
        </div>
        <div>
          <label className="label">Attempt</label>
          <select className="select" value={attempt} onChange={(e) => setAttempt(Number(e.target.value))}>
            <option value={1}>Attempt 1</option>
            <option value={2}>Attempt 2</option>
            <option value={3}>Attempt 3</option>
          </select>
        </div>
      </div>

      <p style={{ fontSize: 13, color: 'var(--muted)', margin: '0 0 12px' }}>
        Speak for <strong>45–90 seconds</strong> explaining the causal flow from memory. PauseGraph normalizes to your personal pace and catches mid-clause stalls plus skipped bridge mechanisms.
      </p>

      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10, marginBottom: 12 }}>
        {!recording ? (
          <button className="btn btn-primary" onClick={startMic} disabled={busy} type="button">
            <Mic size={16} />
            Start Live Recording
          </button>
        ) : (
          <button className="btn btn-danger" onClick={stopMic} type="button">
            <Square size={14} />
            Stop Recording ({elapsed.toFixed(1)}s)
          </button>
        )}

        <button className="btn" onClick={() => fileInputRef.current?.click()} disabled={busy || recording} type="button">
          <Upload size={15} />
          Upload Audio (.wav/.mp3/.webm)
        </button>
        <input ref={fileInputRef} type="file" accept="audio/*" hidden onChange={handleFile} />

        {recordedBlob && !recording && (
          <button className="btn btn-primary" onClick={analyzeRecorded} disabled={busy} type="button">
            {busy ? <Loader2 size={15} className="spin" /> : null}
            Analyze Recording ({elapsed.toFixed(1)}s)
          </button>
        )}
      </div>

      {(recording || busy) && (
        <div style={{ marginTop: 8 }}>
          <div className="meter">
            <div className="meter-fill" style={{ width: `${busy ? 100 : level}%` }} />
          </div>
          <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 5 }}>
            {busy
              ? 'Running local Whisper word timestamps, RMS silence DSP & causal DAG alignment...'
              : `Listening... target 45–90s (${elapsed.toFixed(1)}s elapsed)`}
          </div>
        </div>
      )}

      {error && (
        <div style={{ marginTop: 10, padding: '8px 10px', borderRadius: 8, background: 'var(--red-bg)', color: 'var(--red)', fontSize: 12.5 }}>
          {error}
        </div>
      )}
    </div>
  )
}
