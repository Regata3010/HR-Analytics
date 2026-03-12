const BASE = "/api/fairness";

export interface GroupStats {
  group: string;
  award_count: number;
  avg_message_length: number;
  avg_word_count: number;
  pct_with_numbers: number;
  avg_action_verbs: number;
  avg_trait_adjectives: number;
  avg_cliche_count: number;
  pct_with_cliche: number;
  avg_specificity_score: number;
  category_diversity: number;
  top_categories: string[];
  top_words: { word: string; count: number }[];
}

export interface FairnessGap {
  group: string;
  avg_specificity_score: number;
  z_score: number;
  signal: string;
}

export interface AuditResult {
  group_by: string;
  total_awards: number;
  overall_avg_specificity: number;
  overall_pct_with_numbers: number;
  overall_avg_word_count: number;
  fairness_gaps: FairnessGap[];
  by_group: GroupStats[];
  top_action_verbs_overall: { word: string; count: number }[];
}

export async function listFairnessFiles() {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  const data = await res.json();
  // Handle both old array response and new object response
  if (Array.isArray(data)) return { annotated: data, hr_files: [] };
  return data as { annotated: { filename: string; path: string; size_kb: number }[]; hr_files: { filename: string; path: string; size_kb: number }[] };
}

export async function runAudit(file: string, groupBy: string, hrFile?: string): Promise<AuditResult> {
  const params = new URLSearchParams({ file, group_by: groupBy });
  if (hrFile) params.set("hr_file", hrFile);
  const res = await fetch(`${BASE}/audit?${params}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
