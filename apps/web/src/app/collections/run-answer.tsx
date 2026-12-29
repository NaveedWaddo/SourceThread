"use client";

import type { Run } from "@/lib/questions";
import Link from "next/link";
import { SaveReport } from "../reports/save-report";

const phases: Record<string, string> = {
  queued: "Waiting for processing…", retrieving: "Finding relevant sources…",
  investigating: "Investigating your saved sources…",
  generating: "Writing an answer…", validating: "Checking citations…",
  complete: "Answer ready", failed: "Question failed", cancelled: "Response stopped",
};

export function RunAnswer({ run, onReuse, onDocuments, subject }: { run: Run; onReuse?: () => void; onDocuments?: () => void; subject?: string }) {
  return <article className="mx-auto mb-8 max-w-3xl space-y-5" aria-live="polite">
    <div className="flex justify-end"><div className="max-w-[88%] rounded-2xl rounded-tr-sm bg-emerald-900 px-4 py-3 text-white">
      <p className="mb-1 text-[11px] font-medium text-emerald-200">You</p>
      <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{run.question}</p>
    </div></div>
    <div className="flex justify-start"><div className="min-w-0 max-w-[96%] rounded-2xl rounded-tl-sm border border-stone-200 bg-stone-50 px-4 py-4 sm:px-5">
    <p className="text-xs font-semibold text-emerald-900">SourceThread</p>
    {run.memory_used && run.answer && <Link href="/memory" prefetch={false} className="mt-2 inline-block text-xs text-emerald-900 underline">Account memory included</Link>}
    {run.mode === "investigate" && <p className="mt-1 text-xs text-stone-500">Saved-source investigation · {run.investigation_searches ?? 0} / 2 additional searches</p>}
    <p className="mt-2 text-xs text-stone-500" role="status">{run.status === "accepted" ? "This older question was saved before processing was enabled. Submit a new question to generate an answer." : phases[run.phase] ?? run.status}</p>
    {run.failure && <p className="mt-3" role="alert">{run.failure}</p>}
    {run.status === "cancelled" && <p className="mt-3">You stopped this response. No answer was published. This question still counts toward your daily allowance.</p>}
    {(run.status === "failed" || run.status === "cancelled") && <div className="mt-3 text-sm">
      <div className="flex flex-wrap gap-4">
        {(onReuse || onDocuments) && <button type="button" disabled={!onReuse} onClick={onReuse} className="underline disabled:opacity-50">Use question again</button>}
        {onDocuments ? <button type="button" onClick={onDocuments} className="underline">View documents</button>
          : <Link href={`/collections?open=${run.collection_id}`} className="underline">View collection</Link>}
      </div>
      {(onReuse || onDocuments) && <p className="mt-2 text-xs text-stone-500">This fills the composer for review. Submitting it uses another question from your daily allowance.</p>}
    </div>}
    {run.answer?.outcome === "insufficient_evidence" && <p className="mt-3">The saved sources do not provide enough evidence to answer this question. Add relevant sources or ask a more specific question.</p>}
    {run.answer?.parts.map((part, index) => <p key={index} className="mt-3 whitespace-pre-wrap break-words text-sm leading-7">{part.text}{" "}
      {part.citations.map(label => <a key={label} href={`#citation-${run.id}-${label}`} onClick={() => document.getElementById(`citation-${run.id}-${label}`)?.setAttribute("open", "")} className="ml-1 font-medium text-emerald-900 underline">[{label}]</a>)}
    </p>)}
    {run.answer?.outcome === "answered" && <div className="mt-5 space-y-3"><h3 className="font-medium">Sources</h3>
      {run.citations.filter(c => run.answer?.parts.some(p => p.citations.includes(c.label))).map(c => <details key={c.label} id={`citation-${run.id}-${c.label}`} className="rounded-md border border-stone-200 p-3">
        <summary className="cursor-pointer break-words">[{c.label}] {c.filename} · {c.page_number ? `Page ${c.page_number}` : `Lines ${c.start_line}–${c.end_line}`}</summary>
        <blockquote className="mt-2 whitespace-pre-wrap break-words text-sm">{c.body}</blockquote>
        {c.citation_url && /^https?:\/\//i.test(c.citation_url) && <a href={c.citation_url} target="_blank" rel="noreferrer" className="mt-2 inline-block text-sm text-emerald-900 underline">Open original web page</a>}
      </details>)}
    </div>}
    {run.model && <p className="mt-4 text-xs text-stone-600">{run.generated && run.answer ? "Generated with" : "Selected model:"} {run.model}{run.provider ? ` · ${run.provider === "bedrock" ? "AWS" : "Azure"}` : ""}.{run.answer ? " Check the cited passages for accuracy." : ""}</p>}
    {subject && run.status === "completed" && run.answer?.outcome === "answered" && <SaveReport subject={subject} collection={run.collection_id} run={run.id} question={run.question} />}
    </div></div>
  </article>;
}
