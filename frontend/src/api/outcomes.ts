const BASE = "/api/outcomes";

export interface FeatureImportance {
  feature: string;
  importance: number;
}

export interface LikelihoodMultiplier {
  feature: string;
  multiplier: number;
  high_group_rate: number;
  baseline_rate: number;
  direction: "positive" | "negative";
}

export interface ModelResult {
  model: string;
  target: string;
  baseline_rate?: number;
  auc_score?: number;
  mean_rating?: number;
  r2_score?: number;
  feature_importances: FeatureImportance[];
  likelihood_multipliers?: LikelihoodMultiplier[];
  n_positive?: number;
  n_total: number;
}

export interface InsightCard {
  icon: string;
  outcome: string;
  headline: string;
  detail: string;
  direction: string;
  multiplier: number;
  feature: string;
}

export interface AtRiskEmployee {
  employee_name: string;
  attrition_risk_pct: number;
  total_awards: number;
  recognition_gap_days: number;
  category_diversity: number;
  awards_per_quarter: number;
}

export interface CorrelationResult {
  models: {
    promotion?: ModelResult;
    attrition?: ModelResult;
    performance?: ModelResult;
  };
  insights: InsightCard[];
  top_at_risk_employees: AtRiskEmployee[];
  total_employees: number;
}

export interface RadarRow {
  employee_name: string;
  department: string;
  business_unit: string;
  job_title: string;
  attrition_risk_pct: number;
  risk_level: "Critical" | "High" | "Moderate";
  total_awards: number;
  recognition_gap_days: number;
  category_diversity: number;
  missing_categories: string[];
  recommended_action: string;
  recommended_category: string;
  ghostwriter_prefill: {
    employee_name: string;
    role: string;
    context: string;
    tone: string;
  };
}

export interface RetentionRadarResult {
  at_risk_count: number;
  radar: RadarRow[];
  model_auc: number | null;
}

export async function listOutcomeFiles() {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{
    annotated: { filename: string; path: string; size_kb: number }[];
    outcomes: { filename: string; path: string; size_kb: number }[];
  }>;
}

export async function runCorrelation(
  annotated_file: string,
  outcomes_file: string
): Promise<CorrelationResult> {
  const params = new URLSearchParams({ annotated_file, outcomes_file });
  const res = await fetch(`${BASE}/correlate?${params}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getRetentionRadar(
  annotated_file: string,
  outcomes_file: string
): Promise<RetentionRadarResult> {
  const params = new URLSearchParams({ annotated_file, outcomes_file });
  const res = await fetch(`${BASE}/retention-radar?${params}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
