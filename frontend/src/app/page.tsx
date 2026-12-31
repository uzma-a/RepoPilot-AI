"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, button, card, input, Repo } from "@/lib/api";

type Job = { job_id: number; status: string; stage: string | null; progress: number; error: string | null };

export default function Dashboard() {
  const [repos, setRepos] = useState<Repo[]>([]);
  const [url, setUrl] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api<Repo[]>("/repositories").then(setRepos).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  const running = job && (job.status === "queued" || job.status === "running");
  useEffect(() => {
    if (!job || !running) return;
    const timer = setTimeout(() => {
      api<Job>(`/jobs/${job.job_id}`).then((next) => {
        setJob(next);
        if (next.status === "done") load();
      }).catch((e: Error) => { setError(e.message); setJob({ ...job }); });
    }, 2000);
    return () => clearTimeout(timer);
  }, [job, running, load]);

  const add = () => {
    setError("");
    api<Job>("/repositories", { url }).then(setJob).catch((e: Error) => setError(e.message));
  };

  return (
    <main className="space-y-4">
      <section className={card}>
        <label htmlFor="url" className="font-semibold">Add a public GitHub repository</label>
        <div className="mt-2 flex gap-2">
          <input id="url" className={input} value={url} onChange={(e) => setUrl(e.target.value)}
            placeholder="https://github.com/owner/repository" />
          <button className={button} onClick={add} disabled={!url || !!running}>Index</button>
        </div>
        {job && (
          <p className="mt-2 text-sm" role="status">
            {job.status === "failed" ? job.error : `${job.status}: ${job.stage ?? "waiting"} (${job.progress}%)`}
          </p>
        )}
        {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
      </section>

      {repos.length === 0 && <p className="text-zinc-500">No repositories yet. Add one above.</p>}
      {repos.map((r) => (
        <Link key={r.id} href={`/repo/${r.id}`} className={`${card} block hover:border-indigo-500`}>
          <span className="font-mono font-semibold">{r.name}</span>
          <span className="block text-sm text-zinc-500">
            {r.files ?? 0} files, {r.symbols ?? 0} symbols, {Object.keys(r.languages ?? {}).join(", ")}
          </span>
        </Link>
      ))}
    </main>
  );
}
