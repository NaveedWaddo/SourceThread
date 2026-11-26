"use client";

import { useEffect, useState, type FormEvent } from "react";
import { active, isRun, isSummary, pendingFrom, type Pending, type Run, type Summary } from "@/lib/questions";

const button = "rounded-md bg-emerald-900 px-4 py-2 font-medium text-white disabled:opacity-50";
const phases: Record<string, string> = { queued: "Waiting for processing…", retrieving: "Finding relevant sources…",
  generating: "Writing an answer…", validating: "Checking citations…", complete: "Answer ready", failed: "Question failed" };

export function Questions({ subject, collection }: { subject: string; collection: string }) {
  const storageKey = `sourcethread-question:${subject}:${collection}`;
  const endpoint = `/api/v1/questions?account=${encodeURIComponent(subject)}&collection=${encodeURIComponent(collection)}`;
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState<Pending | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    async function initialize() {
      try {
        const response = await fetch(endpoint, { cache: "no-store", signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12_000)]) });
        const data: unknown = await response.json();
        if (!response.ok || !isSummary(data)) throw new Error("Cannot load question availability. Reload to try again.");
        if (!controller.signal.aborted) {
          setSummary(data);
          const saved = pendingFrom(sessionStorage.getItem(storageKey));
          setPending(saved);
          if (saved) setQuestion(saved.question);
          setLoaded(true);
        }
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Unable to load questions.");
      }
    }
    void initialize();
    return () => controller.abort();
  }, [endpoint, storageKey]);

  const runId = pending?.runId;
  useEffect(() => {
    if (!runId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failures = 0;
    async function poll() {
      try {
        const response = await fetch(`${endpoint}&run=${runId}`, { cache: "no-store", signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12_000)]) });
        const data: unknown = await response.json();
        if (!response.ok || !isRun(data) || data.id !== runId || data.collection_id !== collection) {
          if (response.status === 401 || response.status === 404) {
            setError("This question is no longer accessible. Reload or sign in again.");
            setRun(null);
            setPending(null);
            sessionStorage.removeItem(storageKey);
            return;
          }
          throw new Error("Status is temporarily unavailable. Reconnecting…");
        }
        if (controller.signal.aborted) return;
        setRun(data); setError(""); failures = 0;
        if (active(data.status)) timer = setTimeout(poll, 2000);
      } catch {
        if (!controller.signal.aborted) {
          setError("Status is temporarily unavailable. Reconnecting…");
          timer = setTimeout(poll, Math.min(15000, 2000 * 2 ** Math.min(++failures, 3)));
        }
      }
    }
    void poll();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [runId, endpoint, collection, storageKey]);

  async function send(event: FormEvent) {
    event.preventDefault();
    if (busy || (pending?.runId && !run) || (run && active(run.status))) return;
    setBusy(true); setError("");
    const submission = pending && !pending.runId ? pending : { key: crypto.randomUUID(), question: question.trim() };
    try {
      // Save before sending. A lost HTTP response must not create another paid question.
      sessionStorage.setItem(storageKey, JSON.stringify(submission));
      setPending(submission); setRun(null);
      const response = await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: submission.question, key: submission.key }), signal: AbortSignal.timeout(12_000) });
      const data: unknown = await response.json();
      if (!response.ok) {
        if ([400, 401, 404, 409, 413, 422, 429].includes(response.status)) { setPending(null); sessionStorage.removeItem(storageKey); }
        throw new Error(typeof data === "object" && data !== null && "error" in data && typeof data.error === "string" ? data.error : "Submission failed.");
      }
      if (typeof data !== "object" || data === null || !("run" in data) || !isRun(data.run)
        || data.run.collection_id !== collection || data.run.question !== submission.question) throw new Error("Could not confirm submission. Retry the same question.");
      const saved = { ...submission, runId: data.run.id };
      sessionStorage.setItem(storageKey, JSON.stringify(saved));
      setPending(saved); setRun(data.run);
      const availability: unknown = await (await fetch(endpoint, { cache: "no-store", signal: AbortSignal.timeout(12_000) })).json();
      if (isSummary(availability)) setSummary(availability);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Submission failed."); }
    finally { setBusy(false); }
  }

  const uncertain = pending !== null && !pending.runId;
  const running = run !== null && active(run.status);
  const awaitingRun = Boolean(runId && !run);
  const unavailable = !loaded || summary?.index.status !== "ready" || summary.allowance.remaining === 0;
  return <section className="mt-6 rounded-xl border border-stone-300 bg-white/60 p-5 sm:p-7" aria-labelledby="ask-heading">
    <h2 id="ask-heading" className="font-serif text-2xl">Ask your sources</h2>
    <p className="mt-2 text-sm text-stone-600">Get an answer grounded in this collection, with sources you can inspect.</p>
    {summary && <p className="mt-2 text-sm">{summary.allowance.remaining} of {summary.allowance.limit} questions remaining · resets at midnight India time.</p>}
    {summary && summary.index.status !== "ready" && <p className="mt-2" role="status">Your sources are not ready for answers yet. Complete indexing, then reload this page.</p>}
    <form onSubmit={send} className="mt-4 space-y-3">
      <label htmlFor="source-question" className="block font-medium">Your question</label>
      <textarea id="source-question" required maxLength={4000} rows={3} value={question} disabled={busy || running || awaitingRun || uncertain}
        onChange={event => setQuestion(event.target.value)} className="w-full rounded-md border border-stone-400 bg-white px-3 py-2" />
      <button className={button} disabled={busy || running || awaitingRun || (!uncertain && unavailable)}>{busy ? "Submitting…" : uncertain ? "Retry same submission" : "Ask question"}</button>
    </form>
    {uncertain && <p className="mt-2 text-sm">The submission has not been confirmed. Retrying uses the same request key and does not count twice.</p>}
    {error && <p className="mt-3" role="alert">{error}</p>}
    {run && <div className="mt-5" aria-live="polite">
      <p className="font-medium">{run.question}</p>
      <p className="mt-2 text-sm" role="status">{run.status === "accepted" ? "This older question was saved before answer processing was enabled. Submit it as a new question to generate an answer." : phases[run.phase] ?? run.status}</p>
      {run.failure && <p className="mt-3" role="alert">{run.failure}</p>}
      {run.answer?.outcome === "insufficient_evidence" && <p className="mt-3">The saved sources do not provide enough evidence to answer this question. Add relevant sources or ask a more specific question.</p>}
      {run.answer?.parts.map((part, index) => <p key={index} className="mt-3 whitespace-pre-wrap break-words">{part.text}{" "}
        {part.citations.map(label => <a key={label} href={`#citation-${run.id}-${label}`} onClick={() => document.getElementById(`citation-${run.id}-${label}`)?.setAttribute("open", "")} className="ml-1 font-medium text-emerald-900 underline">[{label}]</a>)}
      </p>)}
      {run.answer?.outcome === "answered" && <div className="mt-5 space-y-3"><h3 className="font-medium">Sources</h3>
        {run.citations.filter(c => run.answer?.parts.some(p => p.citations.includes(c.label))).map(c => <details key={c.label} id={`citation-${run.id}-${c.label}`} className="rounded-md border border-stone-200 p-3">
          <summary className="cursor-pointer break-words">[{c.label}] {c.filename} · {c.page_number ? `Page ${c.page_number}` : `Lines ${c.start_line}–${c.end_line}`}</summary>
          <blockquote className="mt-2 whitespace-pre-wrap break-words text-sm">{c.body}</blockquote>
          {c.citation_url && /^https?:\/\//i.test(c.citation_url) && <a href={c.citation_url} target="_blank" rel="noreferrer" className="mt-2 inline-block text-sm text-emerald-900 underline">Open original web page</a>}
        </details>)}
      </div>}
      {run.model && run.answer && <p className="mt-4 text-xs text-stone-600">Generated with {run.model}. Check the cited passages for accuracy.</p>}
    </div>}
  </section>;
}
