import axios from 'axios'

const api = axios.create({ baseURL: '/api/pipeline' })

export interface PipelineRun {
  id: number
  run_type: 'taxonomy' | 'annotation'
  status: 'pending' | 'running' | 'done' | 'failed' | 'cancelled'
  input_file: string
  output_file: string | null
  total_cost: number | null
  created_at: string
  updated_at: string
}

export interface RunDetail extends PipelineRun {
  config: Record<string, unknown>
  log: string
}

export interface UploadedFile { filename: string; size_kb: number }
export interface TaxonomyFile { filename: string; path: string; size_kb: number }

// Files
export const uploadCSV = (file: File) => {
  const form = new FormData()
  form.append('file', file)
  return api.post<{ filename: string; path: string }>('/upload', form)
}
export const listUploads = () => api.get<UploadedFile[]>('/uploads')
export const listTaxonomies = () => api.get<TaxonomyFile[]>('/taxonomies')

// Taxonomy pipeline
export const runTaxonomy = (body: {
  filename: string
  sample_size: number
  start_batch: number
  end_batch?: number
  compress_every: number
}) => api.post<{ run_id: number; status: string }>('/taxonomy/run', body)

// Annotation pipeline
export const runAnnotation = (body: {
  filename: string
  taxonomy_path: string
  sample_size: number
  temperature: number
  workers: number
}) => api.post<{ run_id: number; status: string }>('/annotation/run', body)

export interface LLMSettings {
  llm_provider: string
  openai_model: string
  allowed_models: string[]
}

// Runs
export const listRuns = () => api.get<PipelineRun[]>('/runs')
export const getRun = (id: number) => api.get<RunDetail>(`/runs/${id}`)
export const getRunLog = (id: number) => api.get<{ log: string; status: string }>(`/runs/${id}/log`)
export const cancelRun = (id: number) => api.post(`/runs/${id}/cancel`)
export const downloadResult = (id: number) => `/api/pipeline/runs/${id}/download`

// Settings
export const getSettings = () => api.get<LLMSettings>('/settings')
export const updateSettings = (body: { openai_model?: string }) => api.patch<LLMSettings>('/settings', body)
