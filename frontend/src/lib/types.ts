export type Severity = "Critical" | "Major" | "Minor" | "Advisory";
export type ReviewStatus = "pending" | "accepted" | "rejected";

export interface ExtractedValue {
  value: number | string | null;
  unit: string;
  page: number | null;
  doc_name?: string;
  chapter: string | null;
  source_text_snippet: string;
  confidence: number;
}

export interface ChainageSection {
  section_id: ExtractedValue;
  from_km: ExtractedValue;
  to_km: ExtractedValue;
  length_km: ExtractedValue;
}

export interface BoqLine {
  item: ExtractedValue;
  qty: ExtractedValue;
  unit: ExtractedValue;
  rate: ExtractedValue;
  amount: ExtractedValue;
}

export interface EvidenceItem {
  page: number | null;
  doc_name?: string;
  chapter: string | null;
  snippet: string;
}

export interface Observation {
  obs_id: string;
  rule_id: string;
  severity: Severity;
  chapter: string;
  page: number | null;
  code_reference: string;
  finding: string;
  evidence: EvidenceItem[];
  suggested_action: string;
  status: ReviewStatus;
  reviewer_note?: string;
  polish_mode: "template" | "llm" | "template_fallback";
}

export interface RuleMeta {
  id: string;
  title: string;
  severity: Severity;
  code_reference: string;
}

export interface ProjectRecord {
  project_length_km: ExtractedValue;
  design_traffic_msa: ExtractedValue[];
  subgrade_cbr: ExtractedValue;
  culvert_count_report: ExtractedValue;
  culvert_count_boq: ExtractedValue;
  chainage_sections: ChainageSection[];
  boq_lines: BoqLine[];
  boq_total: ExtractedValue;
  land_cost_in_summary: ExtractedValue;
  land_cost_in_chapter7: ExtractedValue;
  design_speed_kmph: ExtractedValue;
  lane_width_m: ExtractedValue;
  chapters_present: string[];
}

export interface AnalysisStats {
  page_count: number;
  total_observations: number;
  severity_counts: Record<Severity, number>;
  chapters_detected: number;
  page_types: Record<string, number>;
  skipped_rules: { rule_id: string; note: string }[];
  processing_ms: number;
}

export interface AnalyzeResponse {
  report_id: string;
  filename: string;
  record: ProjectRecord;
  observations: Observation[];
  stats: AnalysisStats;
}
