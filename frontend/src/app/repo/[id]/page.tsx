"use client";
import { useParams } from "next/navigation";
import { useState } from "react";
import { api, button, card, input } from "@/lib/api";

type Source = { path: string; start_line: number; end_line: number; url: string; code: string };
type Answer = { answered: boolean; missing: string; sources: Record<string, Source>;
  claims: { text: string; status: string; evidence: string[]; how_to_check: string | null }[] };
type User = { path: string; symbol: string; depth: number; confidence: string };
type Impact = { direct: User[]; indirect: User[]; tests: User[]; limitations: string;
  routes: { route: string; symbol: string }[] };

export default function Workspace() {
  const { id } = useParams<{ id: string }>();
  const [tab, setTab] = useState<"ask" | "impact">("ask");
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [impact, setImpact] = useState<Impact | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = async () => {
    setBusy(true); setError(""); setAnswer(null); setImpact(null);
    try {
      if (tab === "ask") setAnswer(await api<Answer>(`/repositories/${id}/chat`, { question: text }));
      else setImpact(await api<Impact>(`/repositories/${id}/impact`, { symbol: text.trim() }));
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };

  const cited = answer ? [...new Set(answer.claims.flatMap((c) => c.evidence))] : [];

  return (
    <main className="space-y-4">
      <nav className="flex gap-2">
        {(["ask", "impact"] as const).map((t) => (
          <button key={t} aria-pressed={tab === t} disabled={busy}
            className={`rounded-md border px-3 py-1 ${tab === t ? "border-indigo-500 font-semibold" : "border-zinc-400"}`}
            onClick={() => { setTab(t); setText(""); setError(""); setAnswer(null); setImpact(null); }}>
            {t === "ask" ? "Ask or debug" : "Change impact"}
          </button>
        ))}
      </nav>
      <div className="flex gap-2">
        <input className={input} value={text} onChange={(e) => setText(e.target.value)}
          aria-label={tab === "ask" ? "Question" : "Symbol name"}
          placeholder={tab === "ask" ? "How does login work?" : "Function or class name, e.g. get_current_user"} />
        <button className={button} onClick={run} disabled={busy || text.trim().length < 3}>
          {busy ? "Working…" : tab === "ask" ? "Ask" : "Analyze"}
        </button>
      </div>
      {error && <p className="text-red-600" role="alert">{error}</p>}

      {tab === "ask" && answer && (
        <>
          {!answer.answered && (
            <p className={card}><strong>Not enough evidence.</strong> {answer.missing}</p>
          )}
          {answer.claims.map((c, i) => (
            <div key={i} className={card}>
              <span className={`text-xs font-bold uppercase ${c.status === "confirmed" ? "text-green-600" : "text-amber-600"}`}>
                {c.status}
              </span>
              <p>{c.text} <span className="font-mono text-sm text-zinc-500">[{c.evidence.join(", ")}]</span></p>
              {c.how_to_check && <p className="text-sm text-zinc-500">To check: {c.how_to_check}</p>}
            </div>
          ))}
          {Object.entries(answer.sources).map(([key, s]) => (
            <details key={key} className={card} open={cited.includes(key)}>
              <summary className="cursor-pointer font-mono text-sm break-all">
                {key} {s.path}:{s.start_line}-{s.end_line} {cited.includes(key) ? "(cited)" : "(retrieved, not cited)"}
              </summary>
              <pre className="mt-2 overflow-x-auto text-xs">{s.code}</pre>
              <a className="text-sm text-indigo-600 underline" href={s.url} target="_blank" rel="noreferrer">Open on GitHub</a>
            </details>
          ))}
        </>
      )}

      {tab === "impact" && impact && (
        <>
          {([["Direct", impact.direct], ["Indirect", impact.indirect], ["Tests", impact.tests]] as const).map(([title, list]) => (
            <section key={title} className={card}>
              <h2 className="font-semibold">{title} ({list.length})</h2>
              {list.map((u) => (
                <p key={`${u.path}:${u.symbol}`} className="font-mono text-sm break-all">
                  {u.symbol} <span className="text-zinc-500">{u.path}, {u.confidence}</span>
                </p>
              ))}
              {list.length === 0 && <p className="text-sm text-zinc-500">None traced.</p>}
            </section>
          ))}
          <section className={card}>
            <h2 className="font-semibold">API routes ({impact.routes.length})</h2>
            {impact.routes.map((r) => <p key={r.route + r.symbol} className="font-mono text-sm">{r.route}</p>)}
          </section>
          <p className="text-sm text-amber-600">{impact.limitations}</p>
        </>
      )}
    </main>
  );
}
