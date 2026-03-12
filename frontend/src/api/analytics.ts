import axios from 'axios'

const api = axios.create({ baseURL: '/api/analytics' })

const qs = (csv_path: string, extra?: Record<string, string | number>) => ({
  params: { csv_path, ...extra },
})

export const getFiles = () => api.get<{ filename: string; path: string; size_kb: number }[]>('/files')

export const getSummary = (csv_path: string) => api.get<{
  total_awards: number
  unique_recipients: number
  unique_nominators: number
  num_categories: number
  num_subcategories: number
  avg_per_recipient: number
  date_range: { min: string; max: string }
}>('/summary', qs(csv_path))

export const getCategories = (csv_path: string) =>
  api.get<{ category: string; count: number; pct: number }[]>('/categories', qs(csv_path))

export const getSubcategories = (csv_path: string, category?: string) =>
  api.get<{ category_name: string; subcategory_name: string; count: number; pct: number }[]>(
    '/subcategories', qs(csv_path, category ? { category } : {})
  )

export const getSeasonality = (csv_path: string, granularity = 'month') =>
  api.get<{ date: string; count: number }[]>('/seasonality', qs(csv_path, { granularity }))

export const getTrends = (csv_path: string) =>
  api.get<Record<string, number | string>[]>('/trends', qs(csv_path))

export const getDrift = (csv_path: string) =>
  api.get<Record<string, number>[]>('/drift', qs(csv_path))

export const getInequality = (csv_path: string, group_by = 'recipient') =>
  api.get<{
    gini: number
    group_by: string
    total_entities: number
    top10: { name: string; count: number; pct: number }[]
    lorenz: { x: number; y: number }[]
  }>('/inequality', qs(csv_path, { group_by }))

export const getDeptInequality = (csv_path: string) =>
  api.get<{ department: string; total_awards: number; unique_recipients: number; gini: number }[]>(
    '/inequality/departments', qs(csv_path)
  )
