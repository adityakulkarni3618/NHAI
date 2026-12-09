"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import {
  RESULT_STORAGE_KEY,
  analyzeSample,
  csvDownloadUrl,
  docxDownloadUrl,
} from "@/lib/api";
import type {
  AnalyzeResponse,
  ExtractedValue,
  Observation,
  ReviewStatus,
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

function formatExtracted(ev: ExtractedValue | undefined): string {
  if (!ev || ev.value === null || ev.value === undefined) return "Not found";
  return `${ev.value}${ev.unit ? ` ${ev.unit}` : ""}`;
}

function csvCell(val: string): string {
  const escaped = val.replace(/"/g, '""');
  return `"${escaped}"`;
}

export default function ResultsPage() {
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [observations, setObservations] = useState<Observation[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [severityFilter, setSeverityFilter] = useState<Severity | "ALL">("ALL");
  const [statusFilter, setStatusFilter] = useState<ReviewStatus | "ALL">("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [editingText, setEditingText] = useState<string>("");
  const [isEditing, setIsEditing] = useState(false);
  const [loadingSample, setLoadingSample] = useState(false);
  const [showExtracted, setShowExtracted] = useState(false);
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
      }
    } catch {
      sessionStorage.removeItem(RESULT_STORAGE_KEY);
    }
  }, []);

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
  }, [selectedObs?.obs_id, selectedObs?.finding]);

  function updateObservationStatus(obsId: string, status: ReviewStatus) {
    setObservations((prev) =>
      prev.map((o) => (o.obs_id === obsId ? { ...o, status } : o))
    );
  }

  function saveEditedFinding(obsId: string) {
    setObservations((prev) =>
      prev.map((o) =>
        o.obs_id === obsId ? { ...o, finding: editingText } : o
      )
    );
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

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowExtracted((v) => !v)}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            {showExtracted ? "Hide Extracted Fields" : "View Extracted Fields"}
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
          <a
            href={docxDownloadUrl(result.report_id)}
            className="rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800"
          >
            Download DOCX Report
          </a>
        </div>
      </header>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
        <span>
          Draft findings generated for NHAI reviewing officers. Verify cited
          pages and IRC/MoRTH clauses before finalizing appraisal notes.
        </span>
        <span className="font-medium">
          Review status: {reviewCounts.accepted} accepted,{" "}
          {reviewCounts.rejected} rejected, {reviewCounts.pending} pending
        </span>
      </div>

      {showExtracted && (
        <section className="mt-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Extracted Project Parameters
          </h2>
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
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
                      .map((t) => `${t.value} msa (p.${t.page})`)
                      .join(", ")
                  : "Not found"}
              </div>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50 p-3">
              <div className="text-slate-500">Subgrade CBR / Speed</div>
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
              <div className="text-slate-500">Chapters Detected</div>
              <div className="mt-1 font-semibold text-slate-900">
                {result.stats.chapters_detected}
              </div>
            </div>
          </div>
        </section>
      )}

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

      {/* Filters */}
      <section className="mt-6 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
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
      </section>

      {/* Master-Detail Observation Workspace */}
      {observations.length === 0 ? (
        <section className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-8 text-center">
          <h2 className="text-lg font-semibold text-emerald-900">
            Zero Discrepancies Detected
          </h2>
          <p className="mt-1 text-sm text-emerald-800">
            All evaluated consistency, arithmetic, and completeness rules passed
            on {result.filename}.
          </p>
        </section>
      ) : (
        <section className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs lg:col-span-7">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Chapter / Page</th>
                  <th className="px-4 py-3">Summary</th>
                  <th className="px-4 py-3">Status</th>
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
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs font-semibold text-slate-900">
                        {obs.obs_id}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <span
                          className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                            SEVERITY_BADGE[obs.severity]
                          }`}
                        >
                          {obs.severity}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        <div className="line-clamp-1 font-medium text-slate-800">
                          {obs.chapter}
                        </div>
                        <div>Page {obs.page ?? "N/A"}</div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        <p className="line-clamp-2">{obs.finding}</p>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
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

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-5">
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
                            onClick={() => saveEditedFinding(selectedObs.obs_id)}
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
                          <div className="font-semibold text-slate-800">
                            Page {ev.page ?? "N/A"} |{" "}
                            {ev.chapter || "Unknown Chapter"}
                          </div>
                          <div className="mt-1 font-mono text-slate-700">
                            {ev.snippet}
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="border-t border-slate-200 pt-4">
                    <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Reviewer Decision (Client State)
                    </div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          updateObservationStatus(selectedObs.obs_id, "accepted")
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
                          updateObservationStatus(selectedObs.obs_id, "rejected")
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
                Select an observation from the table to inspect its evidence.
              </p>
            )}
          </div>
        </section>
      )}
    </main>
  );
}
