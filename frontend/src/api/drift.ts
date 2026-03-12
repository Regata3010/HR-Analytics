const BASE = "/api/drift";

export interface DriftCluster {
  cluster_id: number;
  size: number;
  suggested_name: string | null;
  top_terms: string[];
  source_categories: Record<string, number>;
  sample_messages: string[];
  avg_drift_score: number;
}

export interface DriftMessage {
  message: string;
  category_name: string;
  drift_score: number;
  cluster_id: number;
  rec_name: string;
  award_date: string;
}

export interface CategoryDrift {
  category: string;
  total: number;
  drifting: number;
  pct_drifting: number;
  avg_drift_score: number;
}

export interface TimelinePoint {
  month: string;
  avg_drift: number;
  pct_drifting: number;
  total: number;
}

export interface DriftResult {
  total_messages: number;
  drifting_count: number;
  pct_drifting: number;
  avg_drift_score: number;
  threshold_used: number;
  n_clusters: number;
  timeline: TimelinePoint[];
  by_category: CategoryDrift[];
  clusters: DriftCluster[];
  top_drifting_messages: DriftMessage[];
}

export async function listDriftFiles() {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{ filename: string; path: string; size_kb: number }[]>;
}

export async function detectDrift(
  file: string,
  opts?: { threshold?: number; n_clusters?: number; name_clusters?: boolean }
): Promise<DriftResult> {
  const params = new URLSearchParams({ file });
  if (opts?.threshold != null) params.set("threshold", String(opts.threshold));
  if (opts?.n_clusters != null) params.set("n_clusters", String(opts.n_clusters));
  if (opts?.name_clusters) params.set("name_clusters", "true");
  const res = await fetch(`${BASE}/detect?${params}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
