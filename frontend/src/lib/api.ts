import type { AnalyzeResponse, Observation, RuleMeta } from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const RESULT_STORAGE_KEY = "dprguard:latestResult";

export async function checkHealth(): Promise<{ status: string }> {
  const res = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Health check failed (HTTP ${res.status})`);
  }
  return (await res.json()) as { status: string };
}

export async function fetchRules(): Promise<RuleMeta[]> {
  const res = await fetch(`${API_BASE_URL}/rules`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to fetch rules (HTTP ${res.status})`);
  }
  return (await res.json()) as RuleMeta[];
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: string };
    return body.detail || `Request failed with HTTP ${res.status}`;
  } catch {
    return `Request failed with HTTP ${res.status}`;
  }
}

export async function analyzePdf(file: File): Promise<AnalyzeResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/analyze`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return (await res.json()) as AnalyzeResponse;
}

export async function analyzePackage(files: File[]): Promise<AnalyzeResponse> {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }

  const res = await fetch(`${API_BASE_URL}/analyze-package`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return (await res.json()) as AnalyzeResponse;
}

export async function analyzeSample(
  variant: "clean" | "errors"
): Promise<AnalyzeResponse> {
  const res = await fetch(`${API_BASE_URL}/analyze-sample/${variant}`, {
    method: "POST",
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return (await res.json()) as AnalyzeResponse;
}

export async function exportReviewedDocx(
  filename: string,
  observations: Observation[]
): Promise<Blob> {
  const res = await fetch(`${API_BASE_URL}/export/docx`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename, observations }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res));
  }
  return await res.blob();
}

export function csvDownloadUrl(reportId: string): string {
  return `${API_BASE_URL}/report/${reportId}.csv`;
}

export function docxDownloadUrl(reportId: string): string {
  return `${API_BASE_URL}/report/${reportId}.docx`;
}

export function pagePreviewUrl(
  reportId: string,
  pageNo: number,
  highlightSnippets?: string[]
): string {
  const base = `${API_BASE_URL}/report/${reportId}/page/${pageNo}.png`;
  if (!highlightSnippets || highlightSnippets.length === 0) return base;
  const joined = highlightSnippets
    .flatMap((s) => s.split("|"))
    .map((part) => part.trim())
    .filter((part) => part.length >= 2)
    .slice(0, 8)
    .join("|");
  if (!joined) return base;
  return `${base}?q=${encodeURIComponent(joined)}`;
}
