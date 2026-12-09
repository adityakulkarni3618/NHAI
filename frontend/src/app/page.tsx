"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import {
  API_BASE_URL,
  RESULT_STORAGE_KEY,
  analyzePdf,
  analyzeSample,
  checkHealth,
} from "@/lib/api";
import type { AnalyzeResponse } from "@/lib/types";

const MAX_MB = 25;

const CHECK_LIST = [
  { id: "R1", label: "Traffic Consistency (Ch. 2 vs Ch. 4)" },
  { id: "R2", label: "Length vs Chainage Sum (0.5% tol.)" },
  { id: "R3", label: "Culvert Count (Structures vs BOQ)" },
  { id: "R4", label: "BOQ Line Arithmetic (Qty x Rate)" },
  { id: "R5", label: "BOQ Total vs Line Sum" },
  { id: "R6", label: "Cost Summary vs Ch. 7 Cross-Ref" },
  { id: "R7", label: "Required DPR Chapters (1-7)" },
  { id: "R8", label: "IRC:SP:84 & IRC:37 Thresholds" },
];

export default function UploadPage() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [health, setHealth] = useState<"loading" | "ok" | "error">("loading");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [statusNote, setStatusNote] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    checkHealth()
      .then(() => {
        if (!cancelled) setHealth("ok");
      })
      .catch(() => {
        if (!cancelled) setHealth("error");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function validateAndSelect(file: File | null) {
    setError(null);
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are accepted.");
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`File exceeds the ${MAX_MB} MB limit.`);
      return;
    }
    setSelectedFile(file);
  }

  function storeAndNavigate(data: AnalyzeResponse) {
    sessionStorage.setItem(RESULT_STORAGE_KEY, JSON.stringify(data));
    router.push("/results");
  }

  async function handleAnalyzeUpload() {
    if (!selectedFile) return;
    setSubmitting(true);
    setError(null);
    setStatusNote("Reading PDF pages, extracting tables, and checking rules...");
    try {
      const data = await analyzePdf(selectedFile);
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
                : health === "loading"
                  ? "bg-amber-400"
                  : "bg-rose-500"
            }`}
          />
          <span className="text-slate-700">
            API:{" "}
            {health === "ok"
              ? "Connected"
              : health === "loading"
                ? "Checking..."
                : `Offline (${API_BASE_URL})`}
          </span>
        </div>
      </header>

      <section className="mt-8 rounded-xl border border-slate-200 bg-white p-8 shadow-xs">
        <h2 className="text-lg font-semibold text-slate-900">
          Upload DPR Document (PDF)
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Upload a highway DPR PDF (max {MAX_MB} MB) to extract project
          parameters, verify BOQ line totals, and run cross-chapter consistency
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
            const dropped = e.dataTransfer.files?.[0] || null;
            validateAndSelect(dropped);
          }}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              inputRef.current?.click();
            }
          }}
          className={`mt-5 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition ${
            dragActive
              ? "border-blue-600 bg-blue-50"
              : "border-slate-300 bg-slate-50 hover:border-slate-400 hover:bg-slate-100/70"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,application/pdf"
            className="hidden"
            onChange={(e) => validateAndSelect(e.target.files?.[0] || null)}
          />
          <p className="text-sm font-medium text-slate-800">
            {selectedFile
              ? `${selectedFile.name} (${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB)`
              : "Drop a DPR PDF here, or click to browse"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            PDF only | Max {MAX_MB} MB | Processed in memory without logging
          </p>
        </div>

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
            disabled={!selectedFile || submitting}
            onClick={handleAnalyzeUpload}
            className="rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            {submitting ? "Analyzing..." : "Analyze Uploaded PDF"}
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
          Validation Rules Checked (R1-R8)
        </h3>
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {CHECK_LIST.map((rule) => (
            <div
              key={rule.id}
              className="flex items-center gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs text-slate-700"
            >
              <span className="font-mono font-semibold text-blue-700">
                {rule.id}
              </span>
              <span>{rule.label}</span>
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
