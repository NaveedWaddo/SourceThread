"use client";

import type { Run } from "@/lib/questions";

const phases: Record<string, string> = {
  queued: "Waiting for processing…", retrieving: "Finding relevant sources…",
  generating: "Writing an answer…", validating: "Checking citations…",
  complete: "Answer ready", failed: "Question failed",
};

export function RunAnswer({ run }: { run: Run }) {
  return <article className="mt-5 border-b border-stone-200 pb-5" aria-live="polite">
    <p className="font-medium whitespace-pre-wrap break-words">{run.question}</p>
    <p className="mt-2 text-sm" role="status">{run.status === "accepted" ? "This older question was saved before processing was enabled. Submit a new question to generate an answer." : phases[run.phase] ?? run.status}</p>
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
  </article>;
}
