"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  active, isConversationPage, isHistory, isRun, isSummary, isUuid, pendingFrom,
  type Conversation, type Page, type Pending, type Run, type Summary,
} from "@/lib/questions";
import { RunAnswer } from "./run-answer";

const button = "rounded-md bg-emerald-900 px-4 py-2 font-medium text-white disabled:opacity-50";

async function read(url: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(url, { cache: "no-store",
    signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(12_000)]) : AbortSignal.timeout(12_000) });
  if (!response.ok) throw new Error(response.status === 401 ? "Sign in again to continue." : "Could not load saved conversations. Retry or reload this page.");
  return response.json();
}

export function Questions({ subject, collection }: { subject: string; collection: string }) {
  const endpoint = `/api/v1/questions?account=${encodeURIComponent(subject)}&collection=${encodeURIComponent(collection)}`;
  const selectionKey = `sourcethread-conversation:${subject}:${collection}`;
  const [selected, setSelected] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [list, setList] = useState<Page<Conversation>>({ items: [], next_before: null });
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const [loadingMore, setLoadingMore] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const data = await read(`${endpoint}&view=conversations`, controller.signal);
        if (!isConversationPage(data) || data.items.some(c => c.collection_id !== collection)) throw new Error("Invalid conversation list.");
        if (controller.signal.aborted) return;
        setList(data); setError("");
        const stored = sessionStorage.getItem(selectionKey);
        setSelected(isUuid(stored) ? stored : null);
        setReady(true);
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Unable to load conversations.");
      }
    }
    void load();
    return () => controller.abort();
  }, [endpoint, collection, selectionKey, revision]);

  const select = useCallback((id: string | null) => {
    sessionStorage.setItem(selectionKey, id ?? "");
    setSelected(id);
  }, [selectionKey]);
  const created = useCallback((id: string) => {
    select(id); setRevision(value => value + 1);
  }, [select]);

  async function more() {
    if (!list.next_before || loadingMore) return;
    setLoadingMore(true);
    try {
      const data = await read(`${endpoint}&view=conversations&before=${list.next_before}`);
      if (!isConversationPage(data) || data.items.some(c => c.collection_id !== collection)) throw new Error("Invalid conversation list.");
      setList(previous => ({ items: [...previous.items, ...data.items.filter(c => !previous.items.some(p => p.id === c.id))], next_before: data.next_before }));
    } catch { setError("Could not load more conversations. Try again."); }
    finally { setLoadingMore(false); }
  }

  return <section className="mt-6 rounded-xl border border-stone-300 bg-white/60 p-5 sm:p-7" aria-labelledby="ask-heading">
    <h2 id="ask-heading" className="font-serif text-2xl">Conversations with your sources</h2>
    <p className="mt-2 text-sm text-stone-600">Reopen saved answers or continue a conversation. Each follow-up uses one question.</p>
    {error && <p role="alert" className="mt-3">{error} <button className="underline" onClick={() => setRevision(value => value + 1)}>Retry</button></p>}
    {ready && <>
      <div className="mt-4 flex flex-wrap gap-3">
        <button className={button} onClick={() => select(null)}>New conversation</button>
        <label className="flex min-w-0 items-center gap-2">Saved conversations
          <select className="min-w-0 max-w-full rounded border bg-white p-2" value={selected ?? ""} onChange={event => select(event.target.value || null)}>
            <option value="">New conversation</option>
            {selected && !list.items.some(c => c.id === selected) && <option value={selected}>Opened conversation</option>}
            {list.items.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}
          </select>
        </label>
        {list.next_before && <button onClick={() => void more()} disabled={loadingMore} className="underline">{loadingMore ? "Loading…" : "Load more conversations"}</button>}
      </div>
      <ConversationChat key={selected ?? "new"} endpoint={endpoint} subject={subject} collection={collection} conversation={selected} onCreated={created} />
    </>}
  </section>;
}

function ConversationChat({ endpoint, subject, collection, conversation, onCreated }: {
  endpoint: string; subject: string; collection: string; conversation: string | null; onCreated: (id: string) => void;
}) {
  const storageKey = `sourcethread-question:${subject}:${collection}${conversation ? `:${conversation}` : ""}`;
  const [history, setHistory] = useState<Page<Run>>({ items: [], next_before: null });
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState<Pending | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [olderBusy, setOlderBusy] = useState(false);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const alive = useRef(false);
  const requestEpoch = useRef(0);

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failures = 0;
    async function load() {
      const epoch = requestEpoch.current;
      try {
        const availability = await read(endpoint, controller.signal);
        if (!isSummary(availability)) throw new Error("Invalid question availability.");
        const saved = pendingFrom(sessionStorage.getItem(storageKey));
        // Upgrade a confirmed submission saved by the earlier single-question UI.
        if (!conversation && saved?.runId) {
          const old = await read(`${endpoint}&run=${saved.runId}`, controller.signal);
          if (!controller.signal.aborted && isRun(old) && old.collection_id === collection) {
            sessionStorage.removeItem(storageKey); onCreated(old.conversation_id);
          }
          return;
        }
        let data: Page<Run> = { items: [], next_before: null };
        if (conversation) {
          const value = await read(`${endpoint}&conversation=${conversation}`, controller.signal);
          if (!isHistory(value) || value.items.some(r => r.collection_id !== collection || r.conversation_id !== conversation)) throw new Error("Invalid conversation history.");
          data = value;
        }
        if (controller.signal.aborted || epoch !== requestEpoch.current) return;
        setSummary(availability); setPending(saved);
        if (saved) setQuestion(saved.question);
        setHistory(previous => ({ items: [...data.items, ...previous.items.filter(r => !data.items.some(n => n.id === r.id))],
          next_before: previous.items.length > data.items.length ? previous.next_before : data.next_before }));
        setLoaded(true); setError(""); failures = 0;
        if (data.items.some(r => active(r.status))) timer = setTimeout(load, 2000);
      } catch (cause) {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : "Unable to load history.");
          timer = setTimeout(load, Math.min(15000, 2000 * 2 ** Math.min(++failures, 3)));
        }
      }
    }
    void load();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [endpoint, collection, conversation, storageKey, onCreated, revision]);

  async function older() {
    if (!conversation || !history.next_before || olderBusy) return;
    setOlderBusy(true);
    try {
      const data = await read(`${endpoint}&conversation=${conversation}&before=${history.next_before}`);
      if (!isHistory(data) || data.items.some(r => r.collection_id !== collection || r.conversation_id !== conversation)) throw new Error("Invalid history.");
      if (alive.current) setHistory(previous => ({ items: [...previous.items, ...data.items.filter(r => !previous.items.some(p => p.id === r.id))], next_before: data.next_before }));
    } catch { if (alive.current) setError("Could not load older questions. Try again."); }
    finally { if (alive.current) setOlderBusy(false); }
  }

  const running = history.items.some(run => active(run.status));
  async function send(event: FormEvent) {
    event.preventDefault();
    if (!loaded || busy || running) return;
    requestEpoch.current += 1;
    const submission: Pending = pending ?? { key: crypto.randomUUID(), question: question.trim(), conversation_id: conversation };
    setBusy(true); setError("");
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(submission)); setPending(submission);
      const response = await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(submission), signal: AbortSignal.timeout(12_000) });
      const data: unknown = await response.json();
      if (!alive.current) return; // Preserve the key for retry when returning to this conversation.
      if (!response.ok) {
        if ([400, 401, 404, 409, 413, 422, 429].includes(response.status)) {
          sessionStorage.removeItem(storageKey); setPending(null);
        }
        throw new Error(typeof data === "object" && data !== null && "error" in data && typeof data.error === "string" ? data.error : "Could not confirm submission. Retry the same question.");
      }
      if (typeof data !== "object" || data === null || !("run" in data) || !isRun(data.run)
        || data.run.collection_id !== collection || data.run.question !== submission.question
        || (conversation !== null && data.run.conversation_id !== conversation)) throw new Error("Could not confirm submission. Retry the same question.");
      sessionStorage.removeItem(storageKey); setPending(null); setQuestion("");
      if (!conversation) { onCreated(data.run.conversation_id); return; }
      const accepted = data.run;
      setHistory(previous => ({ ...previous, items: [accepted, ...previous.items.filter(r => r.id !== accepted.id)] }));
      setRevision(value => value + 1);
    } catch (cause) { if (alive.current) setError(cause instanceof Error ? cause.message : "Submission failed."); }
    finally { if (alive.current) setBusy(false); }
  }

  const unavailable = !loaded || summary?.index.status !== "ready" || summary.allowance.remaining === 0;
  return <div className="mt-5">
    {history.next_before && <button onClick={() => void older()} disabled={olderBusy} className="underline">{olderBusy ? "Loading…" : "Load older questions"}</button>}
    {[...history.items].sort((a, b) => a.id.localeCompare(b.id)).map(run => <RunAnswer key={run.id} run={run} />)}
    {summary && <p className="mt-4 text-sm">{summary.allowance.remaining} of {summary.allowance.limit} questions remaining · resets at midnight India time.</p>}
    {summary && summary.index.status !== "ready" && <p className="mt-2" role="status">Your sources are not ready for answers yet. Complete indexing, then reload this page.</p>}
    <form onSubmit={send} className="mt-4 space-y-3">
      <label htmlFor="source-question" className="block font-medium">{conversation ? "Ask a follow-up" : "Your question"}</label>
      <textarea id="source-question" required maxLength={4000} rows={3} value={question} disabled={busy || running || pending !== null}
        onChange={event => setQuestion(event.target.value)} className="w-full rounded-md border border-stone-400 bg-white px-3 py-2" />
      <button className={button} disabled={busy || running || !loaded || (!pending && unavailable)}>{busy ? "Submitting…" : pending ? "Retry same submission" : conversation ? "Ask follow-up" : "Ask question"}</button>
    </form>
    {pending && <p className="mt-2 text-sm">Submission is unconfirmed. Retrying uses the same request key and does not count twice.</p>}
    {error && <p className="mt-3" role="alert">{error} <button className="underline" onClick={() => setRevision(value => value + 1)}>Refresh status</button></p>}
  </div>;
}
