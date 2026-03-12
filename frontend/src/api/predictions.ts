import axios from 'axios'

const api = axios.create({ baseURL: '/api/predictions' })

export interface AnnotatedFile { filename: string; path: string; size_kb: number }

export interface CategoryPrediction {
  category: string
  confidence: number
}

export interface AtRiskEmployee {
  rec_name: string
  rec_department_name: string
  rec_business_unit_name: string
  recent_count: number
  prior_count: number
  drop_pct: number
}

export interface HighPerformer {
  rec_name: string
  rec_department_name: string
  rec_business_unit_name: string
  award_count: number
  category_diversity: number
  avg_value: number
  top_category: string
  score: number
}

export interface ClusterPoint {
  x: number
  y: number
  label: string
  message: string
}

export const listPredictionFiles = () => api.get<AnnotatedFile[]>('/files')

export const predictCategory = (text: string, file: string) =>
  api.post<{ predictions: CategoryPrediction[] }>('/category-predict', { text, file })

export const retrainModel = (file: string) =>
  api.post('/category-predict/retrain', null, { params: { file } })

export const getAttritionRisk = (file: string) =>
  api.get<AtRiskEmployee[]>('/attrition-risk', { params: { file } })

export const getHighPerformers = (file: string) =>
  api.get<HighPerformer[]>('/high-performers', { params: { file } })

export const getClusters = (file: string) =>
  api.get<{ points: ClusterPoint[] }>('/clusters', { params: { file } })
