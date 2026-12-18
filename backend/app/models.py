from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class ConceptNode(BaseModel):
    id: str
    label: str
    short_desc: str = ""
    keywords: list[str] = Field(default_factory=list)
    level: int = 0
    drill_prompt: str = ""


class CausalEdge(BaseModel):
    source: str
    target: str
    mechanism_label: str = ""
    mechanism_keywords: list[str] = Field(default_factory=list)


class QuizQuestion(BaseModel):
    id: str
    question: str
    answer_hint: str = ""


class TopicCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    domain: str = "General"
    difficulty: str = "Intermediate"
    summary_notes: str = Field(min_length=40, max_length=15000)
    use_opencode: bool = True


class TopicUpdateGraphRequest(BaseModel):
    nodes: list[ConceptNode]
    edges: list[CausalEdge]


class Topic(BaseModel):
    id: str
    title: str
    domain: str = "General"
    difficulty: str = "Intermediate"
    summary_notes: str
    nodes: list[ConceptNode]
    edges: list[CausalEdge]
    transfer_quiz: list[QuizQuestion] = Field(default_factory=list)
    dag_source: str = "curated"
    created_at: str = ""


class WordTimestamp(BaseModel):
    word: str
    start: float
    end: float
    probability: float = 1.0


class SilenceInterval(BaseModel):
    start: float
    end: float
    duration: float
    is_boundary: bool = False
    is_mid_clause_spike: bool = False
    before_word: str = ""
    after_word: str = ""


class DisfluencyEvent(BaseModel):
    kind: Literal["filler", "self_repair", "repetition", "pause_spike", "wpm_collapse"]
    start: float
    end: float
    text: str
    severity: float = 1.0


class WpmPoint(BaseModel):
    time_s: float
    wpm: float
    normalized_ratio: float
    is_collapse: bool = False


class DSPProfile(BaseModel):
    duration_s: float
    word_count: int
    noise_floor_rms: float
    snr_db: float
    baseline_wpm: float
    baseline_pause_s: float
    baseline_boundary_pause_s: float
    silences: list[SilenceInterval] = Field(default_factory=list)
    disfluencies: list[DisfluencyEvent] = Field(default_factory=list)
    wpm_curve: list[WpmPoint] = Field(default_factory=list)
    waveform_peaks: list[float] = Field(default_factory=list)


NodeStatus = Literal["fluent_covered", "fluent_skip", "acoustic_stumble", "unmentioned"]
EdgeStatus = Literal["covered", "fluent_skip", "weak_link", "unreached"]


class NodeAlignment(BaseModel):
    node_id: str
    label: str
    short_desc: str = ""
    level: int = 0
    status: NodeStatus
    coverage_score: float = 0.0
    matched_terms: list[str] = Field(default_factory=list)
    start_s: float | None = None
    end_s: float | None = None
    clip_start_s: float | None = None
    clip_end_s: float | None = None
    local_wpm: float | None = None
    wpm_ratio: float | None = None
    max_pause_s: float = 0.0
    stumble_events: list[DisfluencyEvent] = Field(default_factory=list)
    reason: str = ""
    drill_prompt: str = ""
    transcript_excerpt: str = ""


class EdgeAlignment(BaseModel):
    source: str
    target: str
    mechanism_label: str = ""
    status: EdgeStatus
    mechanism_score: float = 0.0
    matched_keywords: list[str] = Field(default_factory=list)
    reason: str = ""


class SessionSummary(BaseModel):
    id: str
    topic_id: str
    topic_title: str
    attempt_number: int = 1
    parent_session_id: str | None = None
    speaker_label: str = "Local Speaker"
    is_synthetic: bool = False
    duration_s: float
    readiness_score: float
    green_count: int
    amber_count: int
    red_count: int
    slate_count: int
    created_at: str


class SessionAnalysis(SessionSummary):
    transcript: str
    words: list[WordTimestamp]
    dsp: DSPProfile
    node_alignments: list[NodeAlignment]
    edge_alignments: list[EdgeAlignment]
    whisper_model: str = "base.en"
    warnings: list[str] = Field(default_factory=list)
    audio_url: str


class DrillPromptResponse(BaseModel):
    node_id: str
    label: str
    drill_prompt: str
    target_keywords: list[str]
    coaching_tip: str
    source: str


class DiffItem(BaseModel):
    node_id: str
    label: str
    before_status: NodeStatus
    after_status: NodeStatus
    improved: bool
    regressed: bool
    pause_delta_s: float
    wpm_ratio_before: float | None = None
    wpm_ratio_after: float | None = None


class SessionDiff(BaseModel):
    topic_id: str
    before_session_id: str
    after_session_id: str
    readiness_before: float
    readiness_after: float
    readiness_delta: float
    resolved_gaps: int
    remaining_gaps: int
    node_diffs: list[DiffItem]


class CrossoverRunInput(BaseModel):
    participant_id: str
    display_name: str
    topic_before_id: str
    topic_after_id: str
    quiz_before_score: float = Field(ge=0.0, le=100.0)
    quiz_after_score: float = Field(ge=0.0, le=100.0)
    gaps_caught_after: int = Field(ge=0)
    attempt1_readiness: float = 0.0
    attempt2_readiness: float = 0.0
    notes: str = ""
    is_synthetic: bool = False
    session_before_id: str | None = None
    session_after_id: str | None = None


class OpenCodeModelInfo(BaseModel):
    id: str
    name: str
    description: str = ""
    is_default: bool = False


class LLMStatusResponse(BaseModel):
    provider: str = "opencode"
    cli_available: bool
    cli_path: str | None = None
    active_model: str
    fallback_chain: list[str]
    available_free_models: list[OpenCodeModelInfo]
    last_error: str | None = None
    uses_api_key: bool = False
