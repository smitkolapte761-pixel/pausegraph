import type {
  DrillPromptResponse,
  LLMStatusResponse,
  SessionAnalysis,
  SessionDiff,
  SessionSummary,
  Topic,
} from './types'

async function check<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.text().catch(() => '')
    throw new Error(body || `Request failed (${res.status})`)
  }
  return res.json() as Promise<T>
}

export const api = {
  listTopics: () => fetch('/api/topics').then((r) => check<Topic[]>(r)),
  getTopic: (id: string) => fetch(`/api/topics/${id}`).then((r) => check<Topic>(r)),
  createTopic: (payload: {
    title: string
    domain: string
    difficulty?: string
    summary_notes: string
    use_opencode: boolean
  }) =>
    fetch('/api/topics', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then((r) => check<Topic>(r)),
  uploadTopicFile: (form: FormData) =>
    fetch('/api/topics/upload', { method: 'POST', body: form }).then((r) => check<Topic>(r)),
  updateTopicGraph: (topicId: string, nodes: Topic['nodes'], edges: Topic['edges']) =>
    fetch(`/api/topics/${topicId}/graph`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nodes, edges }),
    }).then((r) => check<Topic>(r)),

  listSessions: (topicId?: string) =>
    fetch(`/api/sessions${topicId ? `?topic_id=${encodeURIComponent(topicId)}` : ''}`).then((r) =>
      check<SessionSummary[]>(r),
    ),
  getSession: (id: string) => fetch(`/api/sessions/${id}`).then((r) => check<SessionAnalysis>(r)),
  analyzeAudio: (form: FormData) =>
    fetch('/api/sessions/analyze', { method: 'POST', body: form }).then((r) =>
      check<SessionAnalysis>(r),
    ),
  getDrill: (sessionId: string, nodeId: string, useOpencode = false) =>
    fetch(`/api/sessions/${sessionId}/drill/${nodeId}?use_opencode=${useOpencode}`).then((r) =>
      check<DrillPromptResponse>(r),
    ),
  getDiff: (beforeId: string, afterId: string) =>
    fetch(`/api/sessions/${beforeId}/diff/${afterId}`).then((r) => check<SessionDiff>(r)),

  getBenchmarks: () => fetch('/api/benchmarks').then((r) => check<any>(r)),
  getStudies: () => fetch('/api/studies').then((r) => check<any>(r)),
  addStudyRun: (payload: any) =>
    fetch('/api/studies/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }).then((r) => check<any>(r)),

  getExportOverview: () => fetch('/api/exports/overview').then((r) => check<any>(r)),
  getLLMStatus: (refresh = false) =>
    fetch(`/api/llm/status?refresh=${refresh}`).then((r) => check<LLMStatusResponse>(r)),
  setLLMModel: (model: string) =>
    fetch('/api/llm/model', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model }),
    }).then((r) => check<{ active_model: string; uses_api_key: boolean }>(r)),
  probeLLM: () => fetch('/api/llm/probe', { method: 'POST' }).then((r) => check<any>(r)),
}
