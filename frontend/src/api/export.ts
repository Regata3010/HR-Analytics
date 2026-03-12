const BASE = "/api/export";

export type ExportFileEntry = { filename: string; path: string; size_kb: number };

export async function listExportFiles(): Promise<{
  annotated: ExportFileEntry[];
  outcomes: ExportFileEntry[];
  hr: ExportFileEntry[];
}> {
  const res = await fetch(`${BASE}/files`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function downloadPowerBI(
  annotatedFile?: string,
  outcomesFile?: string,
  hrFile?: string,
): Promise<Blob> {
  const params = new URLSearchParams();
  if (annotatedFile) params.set("annotated_file", annotatedFile);
  if (outcomesFile)  params.set("outcomes_file",  outcomesFile);
  if (hrFile)        params.set("hr_file",         hrFile);

  const res = await fetch(`${BASE}/powerbi?${params.toString()}`);
  if (!res.ok) throw new Error(await res.text());
  return res.blob();
}
