const BASE = "/api/managers";

export interface BlindSpot {
  category: string;
  pct: number;
  message: string;
}

export interface ManagerRow {
  rank: number;
  nom_name: string;
  department: string;
  business_unit: string;
  frequency: number;
  unique_recipients: number;
  avg_specificity: number;
  pct_with_numbers: number;
  avg_message_words: number;
  category_diversity: number;
  categories_used: string[];
  days_since_last_nomination: number | null;
  blind_spot: BlindSpot | null;
  composite_score: number;
  score_frequency: number;
  score_specificity: number;
  score_diversity: number;
  score_recency: number;
}

export interface CompanyAvg {
  avg_frequency: number;
  avg_specificity: number;
  avg_category_diversity: number;
  avg_composite_score: number;
  pct_with_blind_spot: number;
}

export interface LeaderboardResult {
  managers: ManagerRow[];
  stats: {
    total_managers: number;
    total_awards: number;
    blind_spot_count: number;
    never_nominated_recently: number;
  };
  company_avg: CompanyAvg;
}

export async function listManagerFiles() {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<{ filename: string; path: string; size_kb: number }[]>;
}

export async function getLeaderboard(file: string): Promise<LeaderboardResult> {
  const res = await fetch(`${BASE}/leaderboard?file=${encodeURIComponent(file)}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

// ── Coaching Timeline ─────────────────────────────────────────────────────────

export interface CoachingMonthPoint {
  month:             string;
  awards_given:      number;
  avg_specificity:   number | null;
  category_diversity: number;
  composite_score:   number | null;
}

export interface CoachingManager {
  manager_name:  string;
  department:    string;
  business_unit: string;
  latest_score:  number | null;
  delta_3m:      number | null;
  trend:         "improving" | "declining" | "stable";
  best_month:    string | null;
  worst_month:   string | null;
  total_awards:  number;
  months:        CoachingMonthPoint[];
}

export interface CoachingTimelineResult {
  all_months:     string[];
  managers:       CoachingManager[];
  total_managers: number;
}

export async function getCoachingTimeline(file: string): Promise<CoachingTimelineResult> {
  const res = await fetch(`${BASE}/coaching-timeline?file=${encodeURIComponent(file)}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

