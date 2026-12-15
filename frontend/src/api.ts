// API client. The base URL comes from VITE_API_BASE_URL (empty = same origin).
// Money values arrive as strings; Number() is only used for charts.

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''
const HTTP_NO_CONTENT = 204
const GENERIC_ERROR = 'Something went wrong. Please try again.'

export type ScenarioType = 'loan' | 'savings'
export type Payload = Record<string, string | number>

export interface YearRow {
  year: number
  [key: string]: string | number
}

export interface CalcResult {
  yearly: YearRow[]
  [key: string]: string | number | YearRow[]
}

export interface Scenario {
  id: number
  type: ScenarioType
  name: string
  inputs: Payload
  results: Record<string, unknown>
  created_at: string
}

export interface Explanation {
  text: string
  cached: boolean
  model: string
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json()
    // Validation errors come back as a list; the API's own messages are plain strings.
    return typeof body.detail === 'string' ? body.detail : GENERIC_ERROR
  } catch {
    return GENERIC_ERROR
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json' },
  })
  if (!response.ok) {
    throw new Error(await errorMessage(response))
  }
  if (response.status === HTTP_NO_CONTENT) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

export function calculate(type: ScenarioType, inputs: Payload): Promise<CalcResult> {
  return post(`/api/calc/${type}`, inputs)
}

export function saveScenario(type: ScenarioType, name: string, inputs: Payload): Promise<Scenario> {
  return post('/api/scenarios', { type, name, inputs })
}

export function listScenarios(): Promise<Scenario[]> {
  return request('/api/scenarios')
}

export function deleteScenario(id: number): Promise<void> {
  return request(`/api/scenarios/${id}`, { method: 'DELETE' })
}

export function explain(scenarioIds: number[]): Promise<Explanation> {
  return post('/api/explain', { scenario_ids: scenarioIds })
}
