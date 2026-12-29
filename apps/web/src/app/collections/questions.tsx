"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import styles from "./workspace.module.css";
import {
  active, applyRunSnapshot, isConversationPage, isHistory, isModelMenu, isRun, isSummary, isUuid, pendingFrom,
  type Conversation, type ModelMenu, type Page, type Pending, type Run, type Summary,
} from "@/lib/questions";
import { RunAnswer } from "./run-answer";
import { QuestionRequestError, readQuestions as read, rejectedSubmission } from "@/lib/question-requests";
import { readQuestionStream } from "@/lib/question-stream";

const button = "rounded-md bg-emerald-900 px-4 py-2 font-medium text-white disabled:opacity-50";

export function Questions({ subject, collection, name, documents, sourceVersion, processing }: {
  subject: string; collection: string; name: string; documents: ReactNode; sourceVersion: string; processing: boolean;
}) {
  const router = useRouter();
  const [panel, setPanel] = useState("chat");
  const [expired, setExpired] = useState(false);
  const onExpired = useCallback(() => setExpired(true), []);
  const documentsPanel = useRef<HTMLElement>(null);
  const showDocuments = () => {
    setPanel("documents");
    requestAnimationFrame(() => documentsPanel.current?.focus());
  };
  useEffect(() => {
    if (!processing || expired) return;
    const timer = setInterval(() => router.refresh(), 5000);
    return () => clearInterval(timer);
  }, [processing, router, expired]);
  const endpoint = `/api/v1/questions?account=${encodeURIComponent(subject)}&collection=${encodeURIComponent(collection)}`;
  const selectionKey = `sourcethread-conversation:${subject}:${collection}`;
  const [selected, setSelected] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [list, setList] = useState<Page<Conversation>>({ items: [], next_before: null });
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const [loadingMore, setLoadingMore] = useState(false);

  useEffect(() => {
    if (expired) return;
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
        if (!controller.signal.aborted && cause instanceof QuestionRequestError && cause.status === 401) { onExpired(); return; }
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Unable to load conversations.");
      }
    }
    void load();
    return () => controller.abort();
  }, [endpoint, collection, selectionKey, revision, expired, onExpired]);

  const select = useCallback((id: string | null) => {
    sessionStorage.setItem(selectionKey, id ?? "");
    setSelected(id);
    setPanel("chat");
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
    } catch (cause) {
      if (cause instanceof QuestionRequestError && cause.status === 401) onExpired();
      else setError(cause instanceof Error ? cause.message : "Could not load more conversations. Try again.");
    }
    finally { setLoadingMore(false); }
  }

  if (expired) return <section className="rounded-xl border border-amber-200 bg-amber-50 p-6" role="alert">
    <p>Your session expired or your account changed. Sign in again to continue.</p>
    <Link href="/auth/login" className="mt-3 inline-block font-medium underline">Sign in</Link>
  </section>;
  return <section className={styles.workspace} data-view={panel} aria-label="Collection workspace">
    <nav className={styles.tabs} aria-label="Workspace panels">
      {["conversations", "chat", "documents"].map(item => <button key={item} onClick={() => setPanel(item)} aria-pressed={panel === item}
        className={`rounded-lg px-3 py-2 text-sm capitalize ${panel === item ? "bg-emerald-900 text-white" : "text-stone-600 hover:bg-stone-100"}`}>{item}</button>)}
    </nav>
    <div className={styles.panels}>
      <aside className={styles.conversations} aria-label="Saved conversations">
        <div className="border-b border-stone-200 p-4">
          <Link href="/collections" className="text-xs font-medium text-stone-500 hover:text-emerald-900">← All collections</Link>
          <h2 className="mt-3 break-words font-semibold">{name}</h2>
          <Link href={`/reports?collection=${collection}`} className="mt-3 block text-sm text-emerald-900 underline">Saved reports</Link>
          <button disabled={!ready} className={button + " mt-4 w-full text-sm"} onClick={() => select(null)}>+ New conversation</button>
        </div>
        <div className="p-3">
          <h3 className="px-2 py-2 text-xs font-semibold uppercase tracking-wider text-stone-500">Conversations</h3>
          {!ready && !error && <p className="p-2 text-sm text-stone-500" role="status">Loading conversations…</p>}
          {ready && !list.items.length && <p className="p-2 text-sm leading-relaxed text-stone-500">Your conversations will appear here after your first question.</p>}
          <ul className="space-y-1">{list.items.map(c => <li key={c.id}>
            <button onClick={() => select(c.id)} aria-current={selected === c.id ? "page" : undefined}
              className={`w-full rounded-lg px-3 py-3 text-left text-sm break-words ${selected === c.id ? "bg-white font-medium text-emerald-950 shadow-sm ring-1 ring-stone-200" : "text-stone-600 hover:bg-white/70"}`}>{c.title}</button>
          </li>)}</ul>
          {list.next_before && <button onClick={() => void more()} disabled={loadingMore} className="mt-3 px-2 text-sm text-emerald-900 underline">{loadingMore ? "Loading…" : "Load more"}</button>}
        </div>
      </aside>
      <div className={styles.chat}>
        <header className="shrink-0 border-b border-stone-100 px-5 py-4">
          <h2 className="truncate font-semibold">{selected ? list.items.find(c => c.id === selected)?.title ?? "Saved conversation" : "New conversation"}</h2>
          <p className="mt-1 text-xs text-stone-500">Private answers, grounded in your collection</p>
        </header>
        {error && <p role="alert" className="m-4 rounded-lg bg-amber-50 p-3 text-sm">{error} <button className="underline" onClick={() => setRevision(value => value + 1)}>Retry</button></p>}
        {ready && <ConversationChat key={selected ?? "new"} endpoint={endpoint} subject={subject} collection={collection} conversation={selected} sourceVersion={sourceVersion} onCreated={created} onExpired={onExpired} onDocuments={showDocuments} />}
      </div>
      <aside ref={documentsPanel} tabIndex={-1} className={styles.documents} aria-label="Collection documents">{documents}</aside>
    </div>
  </section>;
}

function ConversationChat({ endpoint, subject, collection, conversation, sourceVersion, onCreated, onExpired, onDocuments }: {
  endpoint: string; subject: string; collection: string; conversation: string | null; sourceVersion: string; onCreated: (id: string) => void;
  onExpired: () => void; onDocuments: () => void;
}) {
  const storageKey = `sourcethread-question:${subject}:${collection}${conversation ? `:${conversation}` : ""}`;
  const [history, setHistory] = useState<Page<Run>>({ items: [], next_before: null });
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState<Pending | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [olderBusy, setOlderBusy] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [liveMessage, setLiveMessage] = useState("");
  const [models, setModels] = useState<ModelMenu | null>(null);
  const [modelId, setModelId] = useState("");
  const [mode, setMode] = useState<"answer" | "investigate">("answer");
  const [modelError, setModelError] = useState("");
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const alive = useRef(false);
  const requestEpoch = useRef(0);
  const displayedSources = useRef(sourceVersion);
  const scroll = useRef<HTMLDivElement>(null);
  const nearBottom = useRef(true);
  const olderHeight = useRef<number | null>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const area = scroll.current;
    if (!area) return;
    if (olderHeight.current !== null) {
      area.scrollTop += area.scrollHeight - olderHeight.current;
      olderHeight.current = null;
    } else if (nearBottom.current) area.scrollTop = area.scrollHeight;
  }, [history.items]);

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    async function loadModels() {
      try {
        const menu = await read(`${endpoint}&view=models`, controller.signal);
        if (!isModelMenu(menu)) throw new Error("Invalid model choices.");
        if (controller.signal.aborted) return;
        setModels(menu); setModelError("");
        // Keep an explicit choice even when disabled; ask the user to choose again.
        setModelId(previous => previous || menu.default_id || "");
      } catch (cause) {
        if (controller.signal.aborted) return;
        if (cause instanceof QuestionRequestError && cause.status === 401) onExpired();
        else { setModels(null); setModelError("Model choices are unavailable. Refresh to try again."); }
      }
    }
    void loadModels();
    return () => controller.abort();
  }, [endpoint, onExpired, revision]);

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
        const changed = displayedSources.current !== sourceVersion;
        displayedSources.current = sourceVersion;
        setHistory(previous => changed ? data : ({ items: [...data.items, ...previous.items.filter(r => !data.items.some(n => n.id === r.id))],
          next_before: previous.items.length > data.items.length ? previous.next_before : data.next_before }));
        setLoaded(true); setError(""); failures = 0;
        if (!data.items.some(r => active(r.status)) && !["ready", "failed"].includes(availability.index.status)) timer = setTimeout(load, 5000);
      } catch (cause) {
        if (!controller.signal.aborted && epoch === requestEpoch.current) {
          if (cause instanceof QuestionRequestError && cause.status === 401) { onExpired(); return; }
          setError(cause instanceof Error ? cause.message : "Unable to load history.");
          if (cause instanceof QuestionRequestError && cause.terminal) {
            setLoaded(false); setSummary(null); setHistory({ items: [], next_before: null });
            return;
          }
          timer = setTimeout(load, Math.min(15000, 2000 * 2 ** Math.min(++failures, 3)));
        }
      }
    }
    void load();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [endpoint, collection, conversation, storageKey, onCreated, onExpired, sourceVersion, revision]);

  const activeId = history.items.find(run => active(run.status))?.id;
  useEffect(() => {
    if (!activeId || !conversation) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failures = 0;
    async function connect() {
      const started = Date.now();
      try {
        const terminal = await readQuestionStream(`${endpoint}&run=${activeId}&view=events`,
          { collection, conversation: conversation!, run: activeId! }, controller.signal, run => {
            if (controller.signal.aborted) return;
            setHistory(previous => ({ ...previous, items: applyRunSnapshot(previous.items, run) }));
            setLiveMessage("");
          });
        if (controller.signal.aborted) return;
        if (terminal) { setRevision(value => value + 1); return; }
        if (Date.now() - started < 20_000) throw new Error("Live connection closed early.");
        failures = 0;
        timer = setTimeout(connect, 500);
      } catch (cause) {
        if (controller.signal.aborted) return;
        if (cause instanceof QuestionRequestError && cause.status === 401) { onExpired(); return; }
        if (cause instanceof QuestionRequestError && cause.status === 404) {
          setHistory({ items: [], next_before: null }); setLoaded(false);
          setError(cause.message); return;
        }
        if (++failures >= 4) {
          setLiveMessage("Live updates are disconnected. Use Refresh status to reconnect; your question may still be processing.");
          return;
        }
        setLiveMessage("Reconnecting to live updates… Your question is still saved.");
        timer = setTimeout(connect, Math.min(10000, 1000 * 2 ** failures));
      }
    }
    void connect();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [activeId, endpoint, collection, conversation, onExpired, revision, sourceVersion]);

  async function older() {
    if (!conversation || !history.next_before || olderBusy) return;
    setOlderBusy(true);
    try {
      const data = await read(`${endpoint}&conversation=${conversation}&before=${history.next_before}`);
      if (!isHistory(data) || data.items.some(r => r.collection_id !== collection || r.conversation_id !== conversation)) throw new Error("Invalid history.");
      if (alive.current) {
        olderHeight.current = scroll.current?.scrollHeight ?? null;
        setHistory(previous => ({ items: [...previous.items, ...data.items.filter(r => !previous.items.some(p => p.id === r.id))], next_before: data.next_before }));
      }
    } catch (cause) {
      if (alive.current) {
        if (cause instanceof QuestionRequestError && cause.status === 401) onExpired();
        else setError(cause instanceof Error ? cause.message : "Could not load older questions. Try again.");
      }
    }
    finally { if (alive.current) setOlderBusy(false); }
  }

  const running = history.items.some(run => active(run.status));
  async function stop() {
    if (!activeId || stopping) return;
    requestEpoch.current += 1;
    setStopping(true); setError("");
    try {
      const response = await fetch(`${endpoint}&run=${activeId}&action=cancel`, {
        method: "POST", signal: AbortSignal.timeout(12_000),
      });
      if (!response.ok) throw new QuestionRequestError(response.status, "Could not confirm Stop. Try Stop again or refresh status.");
      const run: unknown = await response.json();
      if (!isRun(run) || run.id !== activeId || run.collection_id !== collection || run.conversation_id !== conversation) throw new Error("Could not confirm Stop. Refresh status.");
      if (!alive.current) return;
      setHistory(previous => ({ ...previous, items: applyRunSnapshot(previous.items, run) }));
      setLiveMessage(""); setRevision(value => value + 1);
    } catch (cause) {
      if (!alive.current) return;
      if (cause instanceof QuestionRequestError && cause.status === 401) onExpired();
      else setError(cause instanceof Error ? cause.message : "Could not confirm Stop. Try again.");
    } finally { if (alive.current) setStopping(false); }
  }
  async function send(event: FormEvent) {
    event.preventDefault();
    if (!loaded || busy || running || (!pending && !models?.items.some(model => model.id === modelId))) return;
    requestEpoch.current += 1;
    nearBottom.current = true;
    const submission: Pending = pending ?? { key: crypto.randomUUID(), question: question.trim(), conversation_id: conversation, model_id: modelId, mode };
    setBusy(true); setError("");
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(submission)); setPending(submission);
      const response = await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(submission), signal: AbortSignal.timeout(12_000) });
      const data: unknown = await response.json();
      if (!alive.current) return; // Preserve the key for retry when returning to this conversation.
      if (!response.ok) {
        if (rejectedSubmission(response.status)) {
          sessionStorage.removeItem(storageKey); setPending(null);
        }
        throw new QuestionRequestError(response.status, typeof data === "object" && data !== null && "error" in data && typeof data.error === "string" ? data.error : "Could not confirm submission. Retry the same question.");
      }
      if (typeof data !== "object" || data === null || !("run" in data) || !isRun(data.run)
        || data.run.collection_id !== collection || data.run.question !== submission.question
        || (submission.model_id != null && data.run.model_id !== submission.model_id)
        || (data.run.mode ?? "answer") !== (submission.mode ?? "answer")
        || (conversation !== null && data.run.conversation_id !== conversation)) throw new Error("Could not confirm submission. Retry the same question.");
      sessionStorage.removeItem(storageKey); setPending(null); setQuestion("");
      if (!conversation) { onCreated(data.run.conversation_id); return; }
      const accepted = data.run;
      setHistory(previous => ({ ...previous, items: [accepted, ...previous.items.filter(r => r.id !== accepted.id)] }));
      setRevision(value => value + 1);
    } catch (cause) {
      if (alive.current) {
        if (cause instanceof QuestionRequestError && cause.status === 401) onExpired();
        else setError(cause instanceof Error ? cause.message : "Submission failed.");
      }
    }
    finally { if (alive.current) setBusy(false); }
  }

  const unavailable = !loaded || summary?.index.status !== "ready" || summary.allowance.remaining === 0
    || !models?.items.some(model => model.id === modelId);
  const displayedModel = pending ? pending.model_id ?? "legacy" : modelId;
  return <div className="flex min-h-0 flex-1 flex-col">
    <div ref={scroll} onScroll={event => { const el = event.currentTarget; nearBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 100; }}
      className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-6 sm:px-8" aria-label="Conversation messages">
    {!history.items.length && <div className="mx-auto flex min-h-48 max-w-md flex-col items-center justify-center py-10 text-center">
      <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 font-serif text-2xl text-emerald-900" aria-hidden="true">S</span>
      <h3 className="font-serif text-2xl">What would you like to explore?</h3>
      <p className="mt-3 text-sm leading-relaxed text-stone-500">Ask a question about your documents, compare details, or follow an idea. Answers include sources you can inspect.</p>
    </div>}
    {history.next_before && <button onClick={() => void older()} disabled={olderBusy} className="underline">{olderBusy ? "Loading…" : "Load older questions"}</button>}
    {[...history.items].sort((a, b) => a.id.localeCompare(b.id)).map(run => <RunAnswer key={run.id} run={run} subject={subject}
      onDocuments={onDocuments} onReuse={!busy && !running && !pending && loaded ? () => {
        setQuestion(run.question); setMode(run.mode ?? "answer"); if (run.model_id) setModelId(run.model_id); composer.current?.focus();
      } : undefined} />)}
    </div>
    <div className="shrink-0 border-t border-stone-100 bg-white px-4 pb-4 pt-3 sm:px-8">
    {running && <div className="mb-3 flex items-center justify-between gap-3 text-xs">
      <span>Stopping keeps this question in your daily usage. A model request already sent may still be billed.</span>
      <button type="button" disabled={stopping} onClick={() => void stop()} className="shrink-0 rounded-md border border-stone-300 px-3 py-2 font-medium disabled:opacity-50">{stopping ? "Stopping…" : "Stop response"}</button>
    </div>}
    {activeId && liveMessage && <p role="status" className="mb-3 text-sm">{liveMessage}{" "}<button type="button" className="underline" onClick={() => setRevision(value => value + 1)}>Refresh status</button></p>}
    {summary && summary.index.status !== "ready" && <p className="mb-3 rounded-lg bg-amber-50 p-3 text-xs text-amber-950" role="status">{summary.index.status === "failed" ? "Source indexing failed. Review your documents. The application owner needs to restore indexing before you can ask questions." : "Add documents or wait for processing to finish. Availability updates automatically."}{" "}<button type="button" className="underline" onClick={onDocuments}>View documents</button>{" "}<button type="button" className="underline" onClick={() => setRevision(value => value + 1)}>Check readiness</button></p>}
    <form onSubmit={send} className="rounded-2xl border border-stone-300 bg-stone-50 p-3 shadow-sm focus-within:border-emerald-700">
      <label className="mb-2 flex items-center gap-2 text-xs">
        <input type="checkbox" checked={(pending ? pending.mode ?? "answer" : mode) === "investigate"}
          disabled={busy || running || pending !== null} onChange={event => setMode(event.target.checked ? "investigate" : "answer")}
          aria-describedby="investigation-help" />
        Investigate saved sources
      </label>
      <p id="investigation-help" className="mb-3 text-xs text-stone-500">May make up to two extra searches and model decisions. Uses one daily question, but can take longer and cost more. Saved sources only.</p>
      <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
        <label htmlFor="answer-model" className="font-medium">Answer model</label>
        <select id="answer-model" value={displayedModel} disabled={busy || running || pending !== null || !models}
          onChange={event => setModelId(event.target.value)} className="max-w-full rounded-md border border-stone-300 bg-white px-2 py-1.5">
          <option value="">{models ? "Choose a model" : "Loading models…"}</option>
          {displayedModel && !models?.items.some(model => model.id === displayedModel) && <option value={displayedModel}>
            {displayedModel === "legacy" ? "Original submission model" : `Unavailable for new questions: ${displayedModel}`}
          </option>}
          {models?.items.map(model => <option key={model.id} value={model.id}>{model.name} · {model.provider === "bedrock" ? "AWS" : "Azure"}</option>)}
        </select>
      </div>
      {models?.items.length === 0 && <p className="mb-2 text-xs">No answer models are enabled. Contact the application owner.</p>}
      {models && modelId && !models.items.some(model => model.id === modelId) && !pending && <p className="mb-2 text-xs">Your selected model is no longer available. Choose another model before submitting.</p>}
      {modelError && <p role="alert" className="mb-2 text-xs">{modelError}{" "}<button type="button" className="underline" onClick={() => setRevision(value => value + 1)}>Refresh models</button></p>}
      <label htmlFor="source-question" className="sr-only">{conversation ? "Ask a follow-up" : "Your question"}</label>
      <textarea ref={composer} id="source-question" required maxLength={4000} rows={3} value={question} disabled={busy || running || pending !== null}
        placeholder={conversation ? "Ask a follow-up about your sources…" : "Ask anything about your documents…"}
        onChange={event => setQuestion(event.target.value)} className="max-h-36 w-full resize-y bg-transparent px-1 py-2 text-sm outline-none" />
      <div className="flex items-center justify-between gap-3">
      <span className="text-xs text-stone-500">{summary ? `${summary.allowance.remaining} / ${summary.allowance.limit} questions left today` : "Checking availability…"}</span>
      <button className={button} disabled={busy || running || !loaded || (!pending && unavailable)}>{busy ? "Submitting…" : pending ? "Retry same submission" : conversation ? "Ask follow-up" : "Ask question"}</button>
      </div>
    </form>
    {pending && <p className="mt-2 text-sm">Submission is unconfirmed. Retrying keeps its original model, mode and request key and does not count twice.</p>}
    {error && <p className="mt-3" role="alert">{error} <button className="underline" onClick={() => setRevision(value => value + 1)}>Refresh status</button></p>}
    <p className="mt-2 text-center text-[11px] text-stone-400">Check citations for accuracy · Allowance resets at midnight India time</p>
    </div>
  </div>;
}
