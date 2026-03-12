const BASE = "/api/roi";

export interface RoiFiles {
  annotated: { filename: string; path: string; size_kb: number }[];
  outcomes:  { filename: string; path: string; size_kb: number }[];
}

export interface WhatIfScenario {
  gap_closure_rate_pct: number;
  estimated_savings:    number;
  net_roi:              number;
  roi_pct:              number;
}

export interface DeptBreakdown {
  department:        string;
  total_employees:   number;
  at_risk_count:     number;
  at_risk_pct:       number;
  projected_cost:    number;
  potential_savings: number;
}

export interface BuBreakdown {
  business_unit:     string;
  total_employees:   number;
  at_risk_count:     number;
  at_risk_pct:       number;
  projected_cost:    number;
  potential_savings: number;
}

export interface AtRiskEmployee {
  name:                  string;
  department:            string;
  job_title:             string;
  recognition_gap_days:  number;
  awards_per_quarter:    number;
  replacement_cost:      number;
}

export interface RoiResult {
  inputs: {
    replacement_cost:  number;
    avg_salary:        number;
    programme_cost:    number;
    drought_threshold: number;
  };
  workforce: {
    total_employees:            number;
    at_risk_count:              number;
    critical_risk_count:        number;
    already_left_count:         number;
    at_risk_pct:                number;
    recognition_coverage_pct:   number;
    total_awards_given:         number;
  };
  financial: {
    projected_attrition_cost:       number;
    estimated_savings:              number;
    net_roi:                        number;
    roi_pct:                        number;
    payback_months:                 number;
    attrition_reduction_rate_pct:   number;
    cost_per_recognised_employee:   number;
  };
  department_breakdown: DeptBreakdown[];
  bu_breakdown:         BuBreakdown[];
  what_if_scenarios:    WhatIfScenario[];
  top_at_risk:          AtRiskEmployee[];
  benchmarks: {
    industry_replacement_cost_note: string;
    gallup_note:                    string;
    recognition_roi_source:         string;
  };
}

export async function listRoiFiles(): Promise<RoiFiles> {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function calculateRoi(
  annotatedFile: string,
  outcomesFile: string,
  replacementCost: number,
  avgSalary: number,
  programmeCost: number,
): Promise<RoiResult> {
  const params = new URLSearchParams({
    annotated_file:   annotatedFile,
    outcomes_file:    outcomesFile,
    replacement_cost: String(replacementCost),
    avg_salary:       String(avgSalary),
    programme_cost:   String(programmeCost),
  });
  const res = await fetch(`${BASE}/calculate?${params}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
