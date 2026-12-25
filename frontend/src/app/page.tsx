"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  API_BASE_URL,
  RESULT_STORAGE_KEY,
  analyzePackage,
  analyzePdf,
  analyzeSample,
  checkHealth,
  fetchRules,
} from "@/lib/api";
import type { AnalyzeResponse, RuleMeta } from "@/lib/types";

const MAX_MB = 25;
const MAX_BYTES = MAX_MB * 1024 * 1024;

const DEFAULT_RULES: RuleMeta[] = [
  { id: "R1", title: "Design Traffic Consistency Across Chapters", severity: "Critical", code_reference: "IRC:37-2018 Cl. 4.4" },
  { id: "R2", title: "Project Length vs Chainage Schedule Sum", severity: "Critical", code_reference: "IRC:SP:84 / Schedule-A" },
  { id: "R3", title: "Culvert Count Consistency (Structures vs BOQ)", severity: "Major", code_reference: "IRC:SP:13 / MoRTH" },
  { id: "R4", title: "BOQ Line Arithmetic Verification (Qty x Rate)", severity: "Critical", code_reference: "NHAI Works Manual" },
  { id: "R5", title: "BOQ Total Reconciliation Against Line Sum", severity: "Critical", code_reference: "NHAI Cost Estimate" },
  { id: "R6", title: "Cross-Reference Completeness (Summary vs Ch. 7)", severity: "Major", code_reference: "NHAI DPR Checklist" },
  { id: "R7", title: "Required DPR Chapters Completeness", severity: "Major", code_reference: "NHAI Standard Format" },
  { id: "R8", title: "IRC Geometric & Subgrade Threshold Check", severity: "Minor", code_reference: "IRC:SP:84 / IRC:37" },
  { id: "R9", title: "Duplicate BOQ Line Item Detection", severity: "Major", code_reference: "NHAI Works Manual" },
  { id: "R10", title: "Chainage Schedule Gap & Overlap Check", severity: "Major", code_reference: "IRC:SP:84 / Schedule-A" },
];

type HealthStatus = "loading" | "waking" | "ok" | "error";

export default function UploadPage() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [health, setHealth] = useState<HealthStatus>("loading");
  const [rules, setRules] = useState<RuleMeta[]>(DEFAULT_RULES);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [statusNote, setStatusNote] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  const pingBackend = useCallback(async (attempt: number) => {
    try {
      await checkHealth();
      setHealth("ok");
      fetchRules()
        .then((list) => {
          if (list.length > 0) setRules(list);
        })
        .catch(() => {});
      return true;
    } catch {
      if (attempt < 4) {
        setHealth("waking");
      } else {
        setHealth("error");
      }
      return false;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    async function runLoop(attempt: number) {
      if (cancelled) return;
      const ok = await pingBackend(attempt);
      if (!ok && !cancelled && attempt < 4) {
        timer = setTimeout(() => {
          void runLoop(attempt + 1);
        }, 4000);
      }
    }

    void runLoop(1);
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [pingBackend]);

  function handleRetryConnection() {
    setHealth("waking");
    void pingBackend(1);
  }

  function validateAndAddFiles(fileList: FileList | null) {
    setError(null);
    if (!fileList || fileList.length === 0) return;

    const incoming = Array.from(fileList);
    for (const f of incoming) {
      if (!f.name.toLowerCase().endsWith(".pdf")) {
        setError(`"${f.name}" is not a PDF. Only PDF files are accepted.`);
        return;
      }
    }

    const merged = [...selectedFiles];
    for (const f of incoming) {
      if (!merged.some((m) => m.name === f.name && m.size === f.size)) {
        merged.push(f);
      }
    }

    const totalSize = merged.reduce((acc, f) => acc + f.size, 0);
    if (totalSize > MAX_BYTES) {
      setError(`Combined upload exceeds the ${MAX_MB} MB limit.`);
      return;
    }
    setSelectedFiles(merged);
  }

  function removeFile(index: number) {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
    setError(null);
  }

  function storeAndNavigate(data: AnalyzeResponse) {
    sessionStorage.setItem(RESULT_STORAGE_KEY, JSON.stringify(data));
    router.push("/results");
  }

  async function handleAnalyzeUpload() {
    if (selectedFiles.length === 0) return;
    setSubmitting(true);
    setError(null);
    setStatusNote(
      selectedFiles.length === 1
        ? "Reading PDF pages, extracting tables, and checking rules..."
        : `Analyzing ${selectedFiles.length} DPR PDF volumes together...`
    );
    try {
      const data =
        selectedFiles.length === 1
          ? await analyzePdf(selectedFiles[0])
          : await analyzePackage(selectedFiles);
      storeAndNavigate(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to analyze PDF.");
    } finally {
      setSubmitting(false);
      setStatusNote("");
    }
  }

  async function handleRunSample(variant: "errors" | "clean") {
    setSubmitting(true);
    setError(null);
    setStatusNote(
      variant === "errors"
        ? "Analyzing sample DPR with planted discrepancies..."
        : "Analyzing clean sample DPR..."
    );
    try {
      const data = await analyzeSample(variant);
      storeAndNavigate(data);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to analyze sample DPR."
      );
    } finally {
      setSubmitting(false);
      setStatusNote("");
    }
  }

  const totalSizeMb = (
    selectedFiles.reduce((acc, f) => acc + f.size, 0) /
    (1024 * 1024)
  ).toFixed(2);

  return (
    <main className="mx-auto min-h-screen max-w-4xl px-6 py-12">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            NHAI Hackathon 8.0
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
            DPRGuard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Automated schedule checks, BOQ arithmetic verification, and
            evidence-linked observation drafting for highway DPRs.
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium shadow-xs">
          <span
            className={`h-2 w-2 rounded-full ${
              health === "ok"
                ? "bg-emerald-500"
                : health === "loading" || health === "waking"
                  ? "bg-amber-400"
                  : "bg-rose-500"
            }`}
          />
          <span className="text-slate-700">
            {health === "ok"
              ? "API: Connected"
              : health === "loading"
                ? "API: Checking..."
                : health === "waking"
                  ? "API: Waking server..."
                  : `API: Offline (${API_BASE_URL})`}
          </span>
          {(health === "waking" || health === "error") && (
            <button
              type="button"
              onClick={handleRetryConnection}
              className="ml-1 font-semibold text-blue-700 hover:underline"
            >
              Retry
            </button>
          )}
        </div>
      </header>

      {health === "waking" && (
        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          Backend server is waking up (Render free tier can take 30-50 seconds
          after inactivity). Retrying connection automatically...
        </div>
      )}

      <section className="mt-8 rounded-xl border border-slate-200 bg-white p-8 shadow-xs">
        <h2 className="text-lg font-semibold text-slate-900">
          Upload DPR Document or Multi-Volume Package (PDF)
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Upload one DPR PDF or multiple volumes (Main Report, BOQ, Structures)
          up to {MAX_MB} MB total to extract parameters and run cross-chapter
          checks.
        </p>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            validateAndAddFiles(e.dataTransfer.files);
          }}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              inputRef.current?.click();
            }
          }}
          className={`mt-5 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
            dragActive
              ? "border-blue-600 bg-blue-50"
              : "border-slate-300 bg-slate-50 hover:border-slate-400 hover:bg-slate-100/70"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,application/pdf"
            className="hidden"
            onChange={(e) => {
              validateAndAddFiles(e.target.files);
              e.target.value = "";
            }}
          />
          <p className="text-sm font-medium text-slate-800">
            {selectedFiles.length > 0
              ? `${selectedFiles.length} PDF file(s) selected (${totalSizeMb} MB total) - click or drop to add more`
              : "Drop one or more DPR PDFs here, or click to browse"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            PDF only | Max {MAX_MB} MB total | Processed in memory without logging
          </p>
        </div>

        {selectedFiles.length > 0 && (
          <ul className="mt-3 space-y-1.5">
            {selectedFiles.map((file, idx) => (
              <li
                key={`${file.name}-${file.size}`}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
              >
                <span className="font-medium text-slate-800">
                  {file.name}{" "}
                  <span className="font-normal text-slate-500">
                    ({(file.size / (1024 * 1024)).toFixed(2)} MB)
                  </span>
                </span>
                <button
                  type="button"
                  onClick={() => removeFile(idx)}
                  className="font-semibold text-slate-500 hover:text-rose-700"
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
        )}

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}

        {submitting && (
          <div className="mt-4 rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">
            {statusNote || "Analyzing PDF..."}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={selectedFiles.length === 0 || submitting}
            onClick={handleAnalyzeUpload}
            className="rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            {submitting
              ? "Analyzing..."
              : selectedFiles.length > 1
                ? `Analyze ${selectedFiles.length} PDFs`
                : "Analyze Uploaded PDF"}
          </button>

          <button
            type="button"
            disabled={submitting}
            onClick={() => handleRunSample("errors")}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-800 transition hover:bg-slate-50 disabled:opacity-50"
          >
            Try Sample DPR (6 Planted Errors)
          </button>

          <button
            type="button"
            disabled={submitting}
            onClick={() => handleRunSample("clean")}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-800 transition hover:bg-slate-50 disabled:opacity-50"
          >
            Try Clean Sample DPR
          </button>
        </div>
      </section>

      <section className="mt-6 rounded-xl border border-slate-200 bg-white p-6">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Validation Rules Checked ({rules.length})
        </h3>
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {rules.map((rule) => (
            <div
              key={rule.id}
              className="flex items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs text-slate-700"
            >
              <div className="flex items-center gap-2">
                <span className="font-mono font-semibold text-blue-700">
                  {rule.id}
                </span>
                <span>{rule.title}</span>
              </div>
              <span className="shrink-0 text-[11px] text-slate-500">
                {rule.severity}
              </span>
            </div>
          ))}
        </div>
        <p className="mt-4 text-xs leading-relaxed text-slate-600">
          All findings are draft observations linked to source pages, snippets,
          and IRC/MoRTH references for review by the NHAI officer.
        </p>
      </section>
    </main>
  );
}
