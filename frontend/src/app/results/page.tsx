"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import {
  RESULT_STORAGE_KEY,
  analyzeSample,
  csvDownloadUrl,
  exportReviewedDocx,
  fetchRules,
  pagePreviewUrl,
} from "@/lib/api";
import { DEFAULT_RULES } from "@/lib/rules";
import type {
  AnalyzeResponse,
  ExtractedValue,
  Observation,
  ReviewStatus,
  RuleMeta,
  Severity,
} from "@/lib/types";

const SEVERITIES: Severity[] = ["Critical", "Major", "Minor", "Advisory"];

const SEVERITY_BADGE: Record<Severity, string> = {
  Critical: "bg-rose-100 text-rose-800 border-rose-200",
  Major: "bg-amber-100 text-amber-800 border-amber-200",
  Minor: "bg-sky-100 text-sky-800 border-sky-200",
  Advisory: "bg-slate-100 text-slate-700 border-slate-200",
};

const STATUS_BADGE: Record<ReviewStatus, string> = {
  pending: "bg-slate-100 text-slate-700",
  accepted: "bg-emerald-100 text-emerald-800",
  rejected: "bg-rose-100 text-rose-800",
};

type ActiveTab = "observations" | "audit" | "extracted";

function formatExtracted(ev: ExtractedValue | undefined): string {
  if (!ev || ev.value === null || ev.value === undefined) return "Not found";
  return `${ev.value}${ev.unit ? ` ${ev.unit}` : ""}`;
}

function asNum(ev: ExtractedValue | undefined): number | null {
  if (!ev || typeof ev.value !== "number") return null;
  return ev.value;
}

function csvCell(val: string): string {
  const escaped = val.replace(/"/g, '""');
  return `"${escaped}"`;
}

export default function ResultsPage() {
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [observations, setObservations] = useState<Observation[]>([]);
  const [rules, setRules] = useState<RuleMeta[]>(DEFAULT_RULES);
  const [activeTab, setActiveTab] = useState<ActiveTab>("observations");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [previewPage, setPreviewPage] = useState<number | null>(null);
  const [previewError, setPreviewError] = useState(false);
  const [severityFilter, setSeverityFilter] = useState<Severity | "ALL">("ALL");
  const [statusFilter, setStatusFilter] = useState<ReviewStatus | "ALL">("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [editingText, setEditingText] = useState<string>("");
  const [isEditing, setIsEditing] = useState(false);
  const [loadingSample, setLoadingSample] = useState(false);
  const [exportingDocx, setExportingDocx] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const raw = sessionStorage.getItem(RESULT_STORAGE_KEY);
    if (!raw) return;
    try {
      const parsed = JSON.parse(raw) as AnalyzeResponse;
      setResult(parsed);
      setObservations(parsed.observations);
      if (parsed.observations.length > 0) {
        setSelectedId(parsed.observations[0].obs_id);
        setPreviewPage(parsed.observations[0].page ?? null);
      }
    } catch {
      sessionStorage.removeItem(RESULT_STORAGE_KEY);
    }
    fetchRules()
      .then((list) => {
        if (list.length > 0) setRules(list);
      })
      .catch(() => {});
  }, []);

  function persistObservations(updated: Observation[]) {
    setObservations(updated);
    if (result) {
      const next = { ...result, observations: updated };
      setResult(next);
      sessionStorage.setItem(RESULT_STORAGE_KEY, JSON.stringify(next));
    }
  }

  const filteredObservations = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return observations.filter((obs) => {
      if (severityFilter !== "ALL" && obs.severity !== severityFilter) {
        return false;
      }
      if (statusFilter !== "ALL" && obs.status !== statusFilter) {
        return false;
      }
      if (q) {
        const hay =
          `${obs.obs_id} ${obs.rule_id} ${obs.chapter} ${obs.finding} ${obs.code_reference}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [observations, severityFilter, statusFilter, searchQuery]);

  const selectedObs = useMemo(
    () =>
      observations.find((o) => o.obs_id === selectedId) ||
      filteredObservations[0] ||
      null,
    [observations, filteredObservations, selectedId]
  );

  const reviewCounts = useMemo(() => {
    const counts = { pending: 0, accepted: 0, rejected: 0 };
    for (const o of observations) {
      counts[o.status] += 1;
    }
    return counts;
  }, [observations]);

  useEffect(() => {
    setIsEditing(false);
    setEditingText(selectedObs?.finding || "");
    setPreviewError(false);
    if (selectedObs) {
      const firstPage =
        selectedObs.evidence.find((e) => e.page !== null)?.page ??
        selectedObs.page ??
        null;
      setPreviewPage(firstPage);
    }
  }, [selectedObs?.obs_id, selectedObs]);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (activeTab !== "observations" || filteredObservations.length === 0) {
        return;
      }
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
        return;
      }
      if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
      e.preventDefault();
      const idx = filteredObservations.findIndex(
        (o) => o.obs_id === selectedObs?.obs_id
      );
      if (e.key === "ArrowDown") {
        const next = filteredObservations[Math.min(idx + 1, filteredObservations.length - 1)];
        if (next) setSelectedId(next.obs_id);
      } else {
        const prev = filteredObservations[Math.max(idx - 1, 0)];
        if (prev) setSelectedId(prev.obs_id);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [activeTab, filteredObservations, selectedObs?.obs_id]);

  function updateObservationStatus(obsId: string, status: ReviewStatus) {
    const updated = observations.map((o) =>
      o.obs_id === obsId ? { ...o, status } : o
    );
    persistObservations(updated);
  }

  function bulkUpdateFilteredStatus(status: ReviewStatus) {
    const targetIds = new Set(filteredObservations.map((o) => o.obs_id));
    const updated = observations.map((o) =>
      targetIds.has(o.obs_id) ? { ...o, status } : o
    );
    persistObservations(updated);
  }

  function updateReviewerNote(obsId: string, reviewerNote: string) {
    const updated = observations.map((o) =>
      o.obs_id === obsId ? { ...o, reviewer_note: reviewerNote } : o
    );
    persistObservations(updated);
  }

  function saveEditedFinding(obsId: string) {
    const updated = observations.map((o) =>
      o.obs_id === obsId ? { ...o, finding: editingText } : o
    );
    persistObservations(updated);
    setIsEditing(false);
  }

  function exportReviewedCsv() {
    if (!result) return;
    const header = [
      "obs_id",
      "rule_id",
      "severity",
      "chapter",
      "page",
      "code_reference",
      "finding",
      "suggested_action",
      "status",
      "reviewer_note",
    ].join(",");
    const rows = observations.map((o) =>
      [
        csvCell(o.obs_id),
        csvCell(o.rule_id),
        csvCell(o.severity),
        csvCell(o.chapter),
        csvCell(o.page !== null ? String(o.page) : ""),
        csvCell(o.code_reference),
        csvCell(o.finding),
        csvCell(o.suggested_action),
        csvCell(o.status),
        csvCell(o.reviewer_note || ""),
      ].join(",")
    );
    const blob = new Blob([[header, ...rows].join("\n")], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `dprguard_reviewed_${result.report_id}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  async function handleExportReviewedDocx() {
    if (!result) return;
    setExportingDocx(true);
    setError(null);
    try {
      const blob = await exportReviewedDocx(result.filename, observations);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `dprguard_reviewed_${result.report_id}.docx`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to export reviewed DOCX."
      );
    } finally {
      setExportingDocx(false);
    }
  }

  async function handleLoadSample() {
    setLoadingSample(true);
    setError(null);
    try {
      const data = await analyzeSample("errors");
      sessionStorage.setItem(RESULT_STORAGE_KEY, JSON.stringify(data));
      setResult(data);
      setObservations(data.observations);
      setSelectedId(data.observations[0]?.obs_id || null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load sample.");
    } finally {
      setLoadingSample(false);
    }
  }

  if (!result) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center px-6 py-12">
        <div className="w-full rounded-xl border border-slate-200 bg-white p-8 text-center shadow-xs">
          <h1 className="text-xl font-semibold text-slate-900">
            No DPR Analysis Loaded
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Upload a DPR PDF on the home page or load the sample DPR to inspect
            review observations.
          </p>
          {error && (
            <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-800">
              {error}
            </div>
          )}
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link
              href="/"
              className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
            >
              Go to Upload Page
            </Link>
            <button
              type="button"
              disabled={loadingSample}
              onClick={handleLoadSample}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50"
            >
              {loadingSample
                ? "Loading Sample..."
                : "Load Sample DPR (6 Errors)"}
            </button>
          </div>
        </div>
      </main>
    );
  }

  const severityCounts = result.stats.severity_counts;
  const rec = result.record;
  const boqComputedSum = rec.boq_lines.reduce(
    (acc, line) => acc + (asNum(line.amount) ?? 0),
    0
  );
  const boqTotalVal = asNum(rec.boq_total);
  const boqTotalMismatch =
    boqTotalVal !== null && Math.abs(boqTotalVal - boqComputedSum) > 1;

  const chainageSum = rec.chainage_sections.reduce(
    (acc, sec) => acc + (asNum(sec.length_km) ?? 0),
    0
  );
  const declaredLen = asNum(rec.project_length_km);
  const chainageMismatch =
    declaredLen !== null &&
    declaredLen > 0 &&
    Math.abs(declaredLen - chainageSum) / declaredLen > 0.005;

  const citedPages = selectedObs
    ? Array.from(
        new Set(
          selectedObs.evidence
            .map((e) => e.page)
            .filter((p): p is number => p !== null)
        )
      )
    : [];

  return (
    <main className="mx-auto min-h-screen max-w-7xl px-6 py-8">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <Link href="/" className="font-medium text-blue-700 hover:underline">
              &lt;- Upload Another DPR
            </Link>
            <span>|</span>
            <span>Report ID: {result.report_id}</span>
            <span>|</span>
            <span>{result.stats.page_count} pages</span>
            <span>|</span>
            <span>{result.stats.processing_ms} ms</span>
          </div>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">
            Review Observations: {result.filename}
          </h1>
        </div>

        <div className="no-print flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50"
          >
            Print Summary
          </button>
          <button
            type="button"
            onClick={exportReviewedCsv}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50"
          >
            Export Reviewed CSV
          </button>
          <a
            href={csvDownloadUrl(result.report_id)}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50"
          >
            Download Raw CSV
          </a>
          <button
            type="button"
            disabled={exportingDocx}
            onClick={handleExportReviewedDocx}
            className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
          >
            {exportingDocx ? "Exporting DOCX..." : "Download Reviewed DOCX"}
          </button>
        </div>
      </header>

      {error && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
          {error}
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
        <span>
          Draft findings generated for NHAI reviewing officers. Verify cited
          pages and IRC/MoRTH clauses before finalizing appraisal notes.
        </span>
        <span className="font-medium">
          Review progress: {reviewCounts.accepted} accepted,{" "}
          {reviewCounts.rejected} rejected, {reviewCounts.pending} pending
        </span>
      </div>

      {/* Summary Cards */}
      <section className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-5">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-xs font-medium uppercase text-slate-500">
            Total Observations
          </div>
          <div className="mt-1 text-2xl font-bold text-slate-900">
            {observations.length}
          </div>
        </div>
        {SEVERITIES.map((sev) => (
          <div
            key={sev}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
          >
            <div className="text-xs font-medium uppercase text-slate-500">
              {sev}
            </div>
            <div className="mt-1 text-2xl font-bold text-slate-900">
              {severityCounts[sev] ?? 0}
            </div>
          </div>
        ))}
      </section>

      {/* Workspace Tabs */}
      <nav className="no-print mt-6 flex flex-wrap gap-2 border-b border-slate-200">
        <button
          type="button"
          onClick={() => setActiveTab("observations")}
          className={`border-b-2 px-4 py-2.5 text-sm font-medium transition ${
            activeTab === "observations"
              ? "border-blue-700 text-blue-700"
              : "border-transparent text-slate-600 hover:text-slate-900"
          }`}
        >
          Observations &amp; Page Preview ({observations.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("audit")}
          className={`border-b-2 px-4 py-2.5 text-sm font-medium transition ${
            activeTab === "audit"
              ? "border-blue-700 text-blue-700"
              : "border-transparent text-slate-600 hover:text-slate-900"
          }`}
        >
          BOQ &amp; Chainage Audit ({rec.boq_lines.length} lines)
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("extracted")}
          className={`border-b-2 px-4 py-2.5 text-sm font-medium transition ${
            activeTab === "extracted"
              ? "border-blue-700 text-blue-700"
              : "border-transparent text-slate-600 hover:text-slate-900"
          }`}
        >
          Extracted Fields &amp; Coverage
        </button>
      </nav>

      {activeTab === "observations" && (
        <>
          <section className="mt-5 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search rule, chapter, code reference, or text..."
              className="min-w-[240px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-blue-600"
            />

            <select
              value={severityFilter}
              onChange={(e) =>
                setSeverityFilter(e.target.value as Severity | "ALL")
              }
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="ALL">All Severities</option>
              {SEVERITIES.map((sev) => (
                <option key={sev} value={sev}>
                  {sev}
                </option>
              ))}
            </select>

            <select
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(e.target.value as ReviewStatus | "ALL")
              }
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="ALL">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="accepted">Accepted</option>
              <option value="rejected">Rejected</option>
            </select>

            {filteredObservations.length > 0 && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => bulkUpdateFilteredStatus("accepted")}
                  className="rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                >
                  Accept Filtered ({filteredObservations.length})
                </button>
                <button
                  type="button"
                  onClick={() => bulkUpdateFilteredStatus("pending")}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Reset Filtered
                </button>
              </div>
            )}
          </section>

          {observations.length === 0 ? (
            <section className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-8 text-center">
              <h2 className="text-lg font-semibold text-emerald-900">
                Zero Discrepancies Detected
              </h2>
              <p className="mt-1 text-sm text-emerald-800">
                All evaluated consistency, arithmetic, and completeness rules
                passed on {result.filename}.
              </p>
            </section>
          ) : (
            <section className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs lg:col-span-6">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                    <tr>
                      <th className="px-3.5 py-3">ID</th>
                      <th className="px-3.5 py-3">Severity</th>
                      <th className="px-3.5 py-3">Chapter / Page</th>
                      <th className="px-3.5 py-3">Summary</th>
                      <th className="px-3.5 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredObservations.map((obs) => {
                      const active = selectedObs?.obs_id === obs.obs_id;
                      return (
                        <tr
                          key={obs.obs_id}
                          onClick={() => setSelectedId(obs.obs_id)}
                          className={`cursor-pointer transition ${
                            active ? "bg-blue-50/70" : "hover:bg-slate-50"
                          }`}
                        >
                          <td className="whitespace-nowrap px-3.5 py-3 font-mono text-xs font-semibold text-slate-900">
                            {obs.obs_id}
                          </td>
                          <td className="whitespace-nowrap px-3.5 py-3">
                            <span
                              className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                                SEVERITY_BADGE[obs.severity]
                              }`}
                            >
                              {obs.severity}
                            </span>
                          </td>
                          <td className="px-3.5 py-3 text-xs text-slate-600">
                            <div className="line-clamp-1 font-medium text-slate-800">
                              {obs.chapter}
                            </div>
                            <div>Page {obs.page ?? "N/A"}</div>
                          </td>
                          <td className="px-3.5 py-3 text-xs text-slate-700">
                            <p className="line-clamp-2">{obs.finding}</p>
                          </td>
                          <td className="whitespace-nowrap px-3.5 py-3">
                            <span
                              className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${
                                STATUS_BADGE[obs.status]
                              }`}
                            >
                              {obs.status}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                    {filteredObservations.length === 0 && (
                      <tr>
                        <td
                          colSpan={5}
                          className="px-4 py-8 text-center text-sm text-slate-500"
                        >
                          No observations match the current filter.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-6">
                {selectedObs ? (
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-4">
                      <div>
                        <span className="font-mono text-xs font-semibold text-slate-500">
                          {selectedObs.obs_id} | {selectedObs.rule_id}
                        </span>
                        <h2 className="mt-0.5 text-lg font-semibold text-slate-900">
                          {selectedObs.chapter}
                        </h2>
                      </div>
                      <span
                        className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                          SEVERITY_BADGE[selectedObs.severity]
                        }`}
                      >
                        {selectedObs.severity}
                      </span>
                    </div>

                    <div className="mt-4 space-y-4 text-sm">
                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                          Applicable Reference
                        </div>
                        <p className="mt-1 font-medium text-slate-800">
                          {selectedObs.code_reference}
                        </p>
                      </div>

                      <div>
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                            Observation Finding
                          </span>
                          {!isEditing && (
                            <button
                              type="button"
                              onClick={() => setIsEditing(true)}
                              className="text-xs font-medium text-blue-700 hover:underline"
                            >
                              Edit text
                            </button>
                          )}
                        </div>

                        {isEditing ? (
                          <div className="mt-2 space-y-2">
                            <textarea
                              rows={4}
                              value={editingText}
                              onChange={(e) => setEditingText(e.target.value)}
                              className="w-full rounded-lg border border-slate-300 p-2.5 text-sm text-slate-900 focus:border-blue-600 focus:outline-none"
                            />
                            <div className="flex gap-2">
                              <button
                                type="button"
                                onClick={() =>
                                  saveEditedFinding(selectedObs.obs_id)
                                }
                                className="rounded-md bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
                              >
                                Save
                              </button>
                              <button
                                type="button"
                                onClick={() => {
                                  setIsEditing(false);
                                  setEditingText(selectedObs.finding);
                                }}
                                className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <p className="mt-1 leading-relaxed text-slate-800">
                            {selectedObs.finding}
                          </p>
                        )}
                      </div>

                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                          Suggested Compliance Action
                        </div>
                        <p className="mt-1 leading-relaxed text-slate-700">
                          {selectedObs.suggested_action}
                        </p>
                      </div>

                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                          Supporting Evidence ({selectedObs.evidence.length})
                        </div>
                        <ul className="mt-2 space-y-2">
                          {selectedObs.evidence.map((ev, idx) => (
                            <li
                              key={`${selectedObs.obs_id}-ev-${idx}`}
                              className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2 font-semibold text-slate-800">
                                <span>
                                  {ev.doc_name ? `${ev.doc_name} | ` : ""}Page{" "}
                                  {ev.page ?? "N/A"} |{" "}
                                  {ev.chapter || "Unknown Chapter"}
                                </span>
                                {ev.page !== null && (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setPreviewError(false);
                                      setPreviewPage(ev.page);
                                    }}
                                    className="font-semibold text-blue-700 hover:underline"
                                  >
                                    Preview p.{ev.page}
                                  </button>
                                )}
                              </div>
                              <div className="mt-1 font-mono text-slate-700">
                                {ev.snippet}
                              </div>
                            </li>
                          ))}
                        </ul>
                      </div>

                      {/* Visual Source Page Preview */}
                      {previewPage !== null && (() => {
                        const pageSnippets = selectedObs.evidence
                          .filter((e) => e.page === previewPage)
                          .map((e) => e.snippet);
                        const previewSrc = pagePreviewUrl(
                          result.report_id,
                          previewPage,
                          pageSnippets
                        );
                        return (
                          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                            <div className="flex flex-wrap items-center justify-between gap-2 pb-2">
                              <span className="text-xs font-semibold text-slate-700">
                                Source Page Preview: Page {previewPage}
                              </span>
                              <div className="flex flex-wrap items-center gap-2">
                                {citedPages.length > 1 && (
                                  <div className="flex flex-wrap gap-1.5">
                                    {citedPages.map((pg) => (
                                      <button
                                        key={pg}
                                        type="button"
                                        onClick={() => {
                                          setPreviewError(false);
                                          setPreviewPage(pg);
                                        }}
                                        className={`rounded px-2 py-0.5 text-xs font-medium ${
                                          previewPage === pg
                                            ? "bg-blue-700 text-white"
                                            : "border border-slate-300 bg-white text-slate-700"
                                        }`}
                                      >
                                        p.{pg}
                                      </button>
                                    ))}
                                  </div>
                                )}
                                <a
                                  href={previewSrc}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-xs font-medium text-blue-700 hover:underline"
                                >
                                  Open full size
                                </a>
                              </div>
                            </div>
                            {previewError ? (
                              <p className="py-4 text-center text-xs text-slate-500">
                                Page preview unavailable (the server cache may
                                have expired or restarted; re-run analysis to
                                view page renders).
                              </p>
                            ) : (
                              /* eslint-disable-next-line @next/next/no-img-element */
                              <img
                                src={previewSrc}
                                alt={`PDF page ${previewPage}`}
                                onError={() => setPreviewError(true)}
                                className="max-h-96 w-full rounded border border-slate-200 bg-white object-contain"
                              />
                            )}
                          </div>
                        );
                      })()}

                      <div>
                        <label
                          htmlFor={`note-${selectedObs.obs_id}`}
                          className="block text-xs font-semibold uppercase tracking-wider text-slate-500"
                        >
                          Officer Remarks (Optional, Included in Exports)
                        </label>
                        <textarea
                          id={`note-${selectedObs.obs_id}`}
                          rows={2}
                          value={selectedObs.reviewer_note || ""}
                          onChange={(e) =>
                            updateReviewerNote(
                              selectedObs.obs_id,
                              e.target.value
                            )
                          }
                          placeholder="Add appraisal committee notes or verification remarks..."
                          className="mt-1.5 w-full rounded-lg border border-slate-300 p-2 text-xs text-slate-900 focus:border-blue-600 focus:outline-none"
                        />
                      </div>

                      <div className="border-t border-slate-200 pt-4">
                        <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                          Reviewer Decision (Saved in Session &amp; Exported to
                          DOCX/CSV)
                        </div>
                        <div className="mt-2 flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              updateObservationStatus(
                                selectedObs.obs_id,
                                "accepted"
                              )
                            }
                            className={`rounded-lg px-4 py-2 text-xs font-semibold transition ${
                              selectedObs.status === "accepted"
                                ? "bg-emerald-700 text-white"
                                : "border border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                            }`}
                          >
                            Accept
                          </button>
                          <button
                            type="button"
                            onClick={() => setIsEditing(true)}
                            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            Edit Text
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              updateObservationStatus(
                                selectedObs.obs_id,
                                "rejected"
                              )
                            }
                            className={`rounded-lg px-4 py-2 text-xs font-semibold transition ${
                              selectedObs.status === "rejected"
                                ? "bg-rose-700 text-white"
                                : "border border-rose-300 bg-rose-50 text-rose-800 hover:bg-rose-100"
                            }`}
                          >
                            Reject
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">
                    Select an observation from the table to inspect its
                    evidence.
                  </p>
                )}
              </div>
            </section>
          )}
        </>
      )}

      {activeTab === "audit" && (
        <section className="mt-6 space-y-6">
          {/* BOQ Audit Table */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  BOQ Arithmetic &amp; Total Reconciliation
                </h2>
                <p className="text-xs text-slate-500">
                  Extracted {rec.boq_lines.length} BOQ line items. Rows with
                  |Qty x Rate - Amount| &gt; 1 INR are highlighted.
                </p>
              </div>
              <div
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                  boqTotalMismatch
                    ? "border-rose-200 bg-rose-50 text-rose-800"
                    : "border-emerald-200 bg-emerald-50 text-emerald-800"
                }`}
              >
                Stated BOQ Total:{" "}
                {boqTotalVal !== null
                  ? `${boqTotalVal.toLocaleString()} INR`
                  : "N/A"}{" "}
                | Line Sum: {boqComputedSum.toLocaleString()} INR
              </div>
            </div>

            {rec.boq_lines.length === 0 ? (
              <p className="text-sm text-slate-500">
                No BOQ line items were extracted from this document.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2.5">Item</th>
                      <th className="px-3 py-2.5 text-right">Qty</th>
                      <th className="px-3 py-2.5">Unit</th>
                      <th className="px-3 py-2.5 text-right">Rate (INR)</th>
                      <th className="px-3 py-2.5 text-right">
                        Expected (Qty x Rate)
                      </th>
                      <th className="px-3 py-2.5 text-right">
                        Stated Amount (INR)
                      </th>
                      <th className="px-3 py-2.5">Page</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {rec.boq_lines.map((line, idx) => {
                      const q = asNum(line.qty) ?? 0;
                      const r = asNum(line.rate) ?? 0;
                      const a = asNum(line.amount) ?? 0;
                      const expected = q * r;
                      const mismatch = Math.abs(expected - a) > 1;
                      return (
                        <tr
                          key={`boq-${idx}`}
                          className={mismatch ? "bg-rose-50/80" : ""}
                        >
                          <td className="px-3 py-2 font-medium text-slate-900">
                            {String(line.item.value ?? "")}
                          </td>
                          <td className="px-3 py-2 text-right font-mono">
                            {q.toLocaleString()}
                          </td>
                          <td className="px-3 py-2">
                            {String(line.unit.value ?? "")}
                          </td>
                          <td className="px-3 py-2 text-right font-mono">
                            {r.toLocaleString()}
                          </td>
                          <td className="px-3 py-2 text-right font-mono">
                            {expected.toLocaleString()}
                          </td>
                          <td
                            className={`px-3 py-2 text-right font-mono font-semibold ${
                              mismatch ? "text-rose-700" : "text-slate-900"
                            }`}
                          >
                            {a.toLocaleString()}
                          </td>
                          <td className="px-3 py-2 text-slate-500">
                            p.{line.item.page ?? "?"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Chainage Schedule Table */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Chainage Schedule Continuity
                </h2>
                <p className="text-xs text-slate-500">
                  Compares Chapter 1 declared project length against the sum of
                  extracted alignment sections (0.5% tolerance).
                </p>
              </div>
              <div
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                  chainageMismatch
                    ? "border-rose-200 bg-rose-50 text-rose-800"
                    : "border-emerald-200 bg-emerald-50 text-emerald-800"
                }`}
              >
                Declared Length:{" "}
                {declaredLen !== null ? `${declaredLen.toFixed(2)} km` : "N/A"}{" "}
                | Section Sum: {chainageSum.toFixed(2)} km
              </div>
            </div>

            {rec.chainage_sections.length === 0 ? (
              <p className="text-sm text-slate-500">
                No chainage schedule sections were extracted.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2.5">Section ID</th>
                      <th className="px-3 py-2.5 text-right">From (km)</th>
                      <th className="px-3 py-2.5 text-right">To (km)</th>
                      <th className="px-3 py-2.5 text-right">Length (km)</th>
                      <th className="px-3 py-2.5">Page</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {rec.chainage_sections.map((sec, idx) => (
                      <tr key={`sec-${idx}`}>
                        <td className="px-3 py-2 font-medium text-slate-900">
                          {String(sec.section_id.value ?? "")}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatExtracted(sec.from_km)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono">
                          {formatExtracted(sec.to_km)}
                        </td>
                        <td className="px-3 py-2 text-right font-mono font-semibold">
                          {formatExtracted(sec.length_km)}
                        </td>
                        <td className="px-3 py-2 text-slate-500">
                          p.{sec.length_km.page ?? "?"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      )}

      {activeTab === "extracted" && (
        <section className="mt-6 space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">
              Extracted Project Parameters
            </h2>
            <div className="mt-4 grid grid-cols-1 gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">Project Length</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {formatExtracted(rec.project_length_km)}
                  {rec.project_length_km.page
                    ? ` (p.${rec.project_length_km.page})`
                    : ""}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">Design Traffic Occurrences</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {rec.design_traffic_msa.length > 0
                    ? rec.design_traffic_msa
                        .map(
                          (t) =>
                            `${t.value} msa (${t.doc_name ? `${t.doc_name} ` : ""}p.${t.page})`
                        )
                        .join(", ")
                    : "Not found"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">Subgrade CBR / Design Speed</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {formatExtracted(rec.subgrade_cbr)} |{" "}
                  {formatExtracted(rec.design_speed_kmph)}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">Culverts (Report vs BOQ)</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {formatExtracted(rec.culvert_count_report)} vs{" "}
                  {formatExtracted(rec.culvert_count_boq)}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">BOQ Total</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {rec.boq_total.value !== null
                    ? `${Number(rec.boq_total.value).toLocaleString()} INR`
                    : "Not found"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">LA Cost (Summary vs Ch. 7)</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {formatExtracted(rec.land_cost_in_summary)} vs{" "}
                  {formatExtracted(rec.land_cost_in_chapter7)}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">Lane Width</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {formatExtracted(rec.lane_width_m)}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-slate-500">Page Types Classified</div>
                <div className="mt-1 font-semibold text-slate-900">
                  {Object.entries(result.stats.page_types)
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(", ") || "N/A"}
                </div>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">
              Validation Coverage Matrix ({rules.length} Rules)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Shows whether each rule passed, flagged discrepancies, or was
              skipped due to missing prerequisite fields.
            </p>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2.5">Rule</th>
                    <th className="px-3 py-2.5">Check Title</th>
                    <th className="px-3 py-2.5">Severity</th>
                    <th className="px-3 py-2.5">Code Reference</th>
                    <th className="px-3 py-2.5">Outcome</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rules.map((rule) => {
                    const flaggedCount = observations.filter(
                      (o) => o.rule_id === rule.id
                    ).length;
                    const skipped = result.stats.skipped_rules.find(
                      (s) => s.rule_id === rule.id
                    );
                    return (
                      <tr key={rule.id}>
                        <td className="px-3 py-2 font-mono font-semibold text-slate-900">
                          {rule.id}
                        </td>
                        <td className="px-3 py-2 font-medium text-slate-800">
                          {rule.title}
                        </td>
                        <td className="px-3 py-2">
                          <span
                            className={`inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                              SEVERITY_BADGE[rule.severity]
                            }`}
                          >
                            {rule.severity}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-slate-600">
                          {rule.code_reference}
                        </td>
                        <td className="px-3 py-2">
                          {flaggedCount > 0 ? (
                            <span className="inline-block rounded-full bg-rose-100 px-2.5 py-0.5 font-semibold text-rose-800">
                              Flagged ({flaggedCount})
                            </span>
                          ) : skipped ? (
                            <span
                              title={skipped.note}
                              className="inline-block rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700"
                            >
                              Skipped
                            </span>
                          ) : (
                            <span className="inline-block rounded-full bg-emerald-100 px-2.5 py-0.5 font-semibold text-emerald-800">
                              Passed
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">
              Skipped Rules &amp; Chapters Detected
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Rules without sufficient extracted fields are skipped cleanly
              instead of guessing values.
            </p>
            {result.stats.skipped_rules.length === 0 ? (
              <p className="mt-3 text-xs font-medium text-emerald-700">
                All 10 validation rules (R1-R10) had enough extracted data to run.
              </p>
            ) : (
              <ul className="mt-3 space-y-1.5 text-xs">
                {result.stats.skipped_rules.map((s) => (
                  <li
                    key={s.rule_id}
                    className="rounded border border-slate-200 bg-slate-50 px-3 py-2 text-slate-700"
                  >
                    <span className="font-mono font-semibold text-slate-900">
                      {s.rule_id}
                    </span>
                    : {s.note}
                  </li>
                ))}
              </ul>
            )}

            <div className="mt-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Detected Chapters ({rec.chapters_present.length})
              </div>
              <div className="mt-2 flex flex-wrap gap-2">
                {rec.chapters_present.map((ch) => (
                  <span
                    key={ch}
                    className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700"
                  >
                    {ch}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
