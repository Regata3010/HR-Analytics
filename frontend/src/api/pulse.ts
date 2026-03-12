const BASE = "/api/pulse";

export interface DroughtEmployee {
  employee_name:                string;
  department:                   string;
  job_title:                    string;
  days_since_last_recognition:  number;
  severity:                     "Critical" | "Warning" | "Info";
}

export interface InactiveManager {
  manager_name:            string;
  department:              string;
  job_title:               string;
  days_since_last_given:   number;
  total_awards_ever:       number;
  severity:                "Critical" | "Warning";
}

export interface PulseAlert {
  type:     string;
  severity: "Critical" | "Warning" | "Info";
  title:    string;
  message:  string;
  action:   string;
}

export interface PulseSummary {
  as_of:   string;
  period:  string;
  volume: {
    this_week:  number;
    prior_week: number;
    delta:      number;
    delta_pct:  number;
    trend:      "up" | "down" | "flat";
  };
  top_category:           string;
  top_category_count:     number;
  recipients_this_week:   number;
  drought_count:          number;
  inactive_manager_count: number;
  droughts:               DroughtEmployee[];
  inactive_managers:      InactiveManager[];
  alerts:                 PulseAlert[];
}

export interface SlackPreview {
  digest:       PulseSummary;
  slack_blocks: { blocks: any[] };
  webhook_tip:  string;
}

export async function listPulseFiles(): Promise<{ filename: string; path: string; size_kb: number }[]> {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getPulseSummary(file: string): Promise<PulseSummary> {
  const res = await fetch(`${BASE}/summary?file=${encodeURIComponent(file)}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getSlackPreview(file: string): Promise<SlackPreview> {
  const res = await fetch(`${BASE}/slack-preview?file=${encodeURIComponent(file)}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
