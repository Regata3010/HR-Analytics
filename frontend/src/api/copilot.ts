import axios from 'axios'

const api = axios.create({ baseURL: '/api/copilot' })

export interface CopilotFiles {
  annotated: { filename: string; path: string; size_kb: number }[]
  taxonomies: { filename: string; path: string }[]
}

export interface GhostWriteRequest {
  employee_name: string
  employee_role: string
  department?: string
  what_they_did: string
  tone: 'warm' | 'formal' | 'enthusiastic' | 'concise'
  target_category?: string
}

export interface ExplainRequest {
  message: string
  taxonomy_path?: string
}

export interface EmployeeStat {
  name: string
  department: string
  total_awards: number
  recent_awards: number
  days_since_last: number
  top_category: string
  categories: string[]
  is_overlooked: boolean
}

export interface TeamViewResponse {
  overview: {
    total_employees: number
    recognised: number
    coverage_pct: number
    overlooked_count: number
    most_common_category: string
    date_range: { from: string; to: string }
  }
  employees: EmployeeStat[]
  category_breakdown: { category: string; count: number; pct: number }[]
  missing_categories: string[]
  overlooked: EmployeeStat[]
  departments: string[]
}

export interface ReportResponse {
  department: string
  period: string
  stats: TeamViewResponse['overview']
  report: string
}

export const getCopilotFiles = () => api.get<CopilotFiles>('/files')
export const getDepartments  = (file: string) => api.get<{ departments: string[] }>('/departments', { params: { file } })

export const ghostWrite   = (body: GhostWriteRequest) => api.post<{ message: string }>('/ghost-write', body)
export const explainMsg   = (body: ExplainRequest) => api.post<{ ml_prediction: any; llm_analysis: any }>('/explain', body)
export const getTeamView  = (file: string, department?: string) =>
  api.get<TeamViewResponse>('/team-view', { params: { file, department: department || '' } })
export const generateReport = (body: { file: string; department?: string; period_label?: string }) =>
  api.post<ReportResponse>('/report', body)
