const BASE = "/api/network";

export interface NetworkNode {
  id: string;
  department: string;
  business_unit: string;
  job_title: string;
  in_degree: number;
  out_degree: number;
  category_diversity: number;
  top_category: string;
  days_since_last_recognition: number | null;
  pagerank: number;
  pagerank_size: number; // 1–10 scaled for rendering
  unique_nominators: number;
  is_isolated: boolean;
  is_giver_only: boolean;
}

export interface NetworkEdge {
  source: string;
  target: string;
  weight: number;
}

export interface NetworkStats {
  total_employees: number;
  total_awards: number;
  total_edges: number;
  isolated_employees: number;
  giver_only_employees: number;
  reciprocal_pairs: number;
  top_connector: string;
  top_connector_pagerank: number;
  departments: string[];
  business_units: string[];
}

export interface NetworkGraph {
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  stats: NetworkStats;
}

export async function listNetworkFiles() {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{ filename: string; path: string; size_kb: number }[]>;
}

export async function getNetworkGraph(
  file: string,
  opts?: { bu?: string; start_date?: string; end_date?: string }
): Promise<NetworkGraph> {
  const params = new URLSearchParams({ file });
  if (opts?.bu) params.set("bu", opts.bu);
  if (opts?.start_date) params.set("start_date", opts.start_date);
  if (opts?.end_date) params.set("end_date", opts.end_date);
  const res = await fetch(`${BASE}/graph?${params}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
