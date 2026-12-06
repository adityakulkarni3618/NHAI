"use client";

import { useEffect, useState } from "react";

type HealthState =
  | { state: "loading" }
  | { state: "ok"; status: string }
  | { state: "error"; message: string };

export default function HomePage() {
  const [health, setHealth] = useState<HealthState>({ state: "loading" });
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  useEffect(() => {
    let cancelled = false;
    fetch(`${apiUrl}/health`)
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as { status: string };
      })
      .then((data) => {
        if (!cancelled) {
          setHealth({ state: "ok", status: data.status });
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : "Request failed";
          setHealth({ state: "error", message });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [apiUrl]);

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center px-6 py-12">
      <div className="w-full rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          DPRGuard
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Automated DPR review and validation prototype.
        </p>

        <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
            Backend Health ({apiUrl}/health)
          </div>
          <div className="mt-2 text-sm font-medium">
            {health.state === "loading" && (
              <span className="text-slate-600">Checking backend status...</span>
            )}
            {health.state === "ok" && (
              <span className="text-emerald-700">Status: {health.status}</span>
            )}
            {health.state === "error" && (
              <span className="text-rose-700">Error: {health.message}</span>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
