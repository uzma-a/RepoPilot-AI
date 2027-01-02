"use client";
import { useEffect, useState } from "react";
import { api, card } from "@/lib/api";

type Run = { name: string; k: number; dataset: string; unverified: number;
  results: Record<string, Record<string, number>> };
const METRICS = ["recall", "precision", "mrr", "ndcg", "latency_ms"];

export default function Evaluation() {
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Run[]>("/evaluations").then(setRuns).catch((e: Error) => setError(e.message));
  }, []);

  return (
    <main className="space-y-4">
      <p className="text-sm text-zinc-500">
        Stored retrieval runs. Dev sets were used for tuning; test sets are held out.
      </p>
      {error && <p className="text-red-600" role="alert">{error}</p>}
      {runs?.length === 0 && <p>No stored runs.</p>}
      {runs?.map((run) => (
        <section key={run.name} className={`${card} overflow-x-auto`}>
          <h2 className="font-semibold">{run.name}: {run.dataset}, top {run.k}
            {run.unverified > 0 && " (provisional)"}</h2>
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr><th className="text-left">Strategy</th>
                {METRICS.map((m) => <th key={m} className="px-2 text-right">{m}</th>)}</tr>
            </thead>
            <tbody>
              {Object.entries(run.results).map(([name, mean]) => (
                <tr key={name} className="border-t border-zinc-300 dark:border-zinc-700">
                  <td className="font-mono">{name}</td>
                  {METRICS.map((m) => (
                    <td key={m} className="px-2 text-right">{mean[m]?.toFixed(m === "latency_ms" ? 0 : 3)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ))}
    </main>
  );
}
