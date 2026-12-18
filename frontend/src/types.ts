export type NodeStatus = 'fluent_covered' | 'fluent_skip' | 'acoustic_stumble' | 'unmentioned'
export type EdgeStatus = 'covered' | 'fluent_skip' | 'weak_link' | 'unreached'

export interface ConceptNode {
  id: string
  label: string
  short_desc: string
  keywords: string[]
  level: number
  drill_prompt: string
}

export interface CausalEdge {
  source: string
  target: string
  mechanism_label: string
  mechanism_keywords: string[]
}

export interface QuizQuestion {
  id: string
  question: string
  answer_hint: string
}

export interface Topic {
  id: string
  title: string
  domain: string
  difficulty: string
  summary_notes: string
  nodes: ConceptNode[]
  edges: CausalEdge[]
  transfer_quiz: QuizQuestion[]
  dag_source: string
  created_at: string
}

export interface WordTimestamp {
  word: string
  start: number
  end: number
  probability: number
}

export interface SilenceInterval {
  start: number
  end: number
  duration: number
  is_boundary: boolean
  is_mid_clause_spike: boolean
  before_word: string
  after_word: string
}

export interface DisfluencyEvent {
  kind: 'filler' | 'self_repair' | 'repetition' | 'pause_spike' | 'wpm_collapse'
  start: number
  end: number
  text: string
  severity: number
}

export interface WpmPoint {
  time_s: number
  wpm: number
  normalized_ratio: number
  is_collapse: boolean
}

export interface DSPProfile {
  duration_s: number
  word_count: number
  noise_floor_rms: number
  snr_db: number
  baseline_wpm: number
  baseline_pause_s: number
  baseline_boundary_pause_s: number
  silences: SilenceInterval[]
  disfluencies: DisfluencyEvent[]
  wpm_curve: WpmPoint[]
  waveform_peaks: number[]
}

export interface NodeAlignment {
  node_id: string
  label: string
  short_desc: string
  level: number
  status: NodeStatus
  coverage_score: number
  matched_terms: string[]
  start_s: number | null
  end_s: number | null
  clip_start_s: number | null
  clip_end_s: number | null
  local_wpm: number | null
  wpm_ratio: number | null
  max_pause_s: number
  stumble_events: DisfluencyEvent[]
  reason: string
  drill_prompt: string
  transcript_excerpt: string
}

export interface EdgeAlignment {
  source: string
  target: string
  mechanism_label: string
  status: EdgeStatus
  mechanism_score: number
  matched_keywords: string[]
  reason: string
}

export interface SessionSummary {
  id: string
  topic_id: string
  topic_title: string
  attempt_number: number
  parent_session_id: string | null
  speaker_label: string
  is_synthetic: boolean
  duration_s: number
  readiness_score: number
  green_count: number
  amber_count: number
  red_count: number
  slate_count: number
  created_at: string
}

export interface SessionAnalysis extends SessionSummary {
  transcript: string
  words: WordTimestamp[]
  dsp: DSPProfile
  node_alignments: NodeAlignment[]
  edge_alignments: EdgeAlignment[]
  whisper_model: string
  warnings: string[]
  audio_url: string
}

export interface DrillPromptResponse {
  node_id: string
  label: string
  drill_prompt: string
  target_keywords: string[]
  coaching_tip: string
  source: string
}

export interface DiffItem {
  node_id: string
  label: string
  before_status: NodeStatus
  after_status: NodeStatus
  improved: boolean
  regressed: boolean
  pause_delta_s: number
  wpm_ratio_before: number | null
  wpm_ratio_after: number | null
}

export interface SessionDiff {
  topic_id: string
  before_session_id: string
  after_session_id: string
  readiness_before: number
  readiness_after: number
  readiness_delta: number
  resolved_gaps: number
  remaining_gaps: number
  node_diffs: DiffItem[]
}

export interface OpenCodeModelInfo {
  id: string
  name: string
  description: string
  is_default: boolean
}

export interface LLMStatusResponse {
  provider: string
  cli_available: boolean
  cli_path: string | null
  active_model: string
  fallback_chain: string[]
  available_free_models: OpenCodeModelInfo[]
  last_error: string | null
  uses_api_key: boolean
}
