"use client";

import { useActionState, useState } from "react";
import type { SearchState } from "@/lib/passage-search";
import { findPassages } from "./actions";

export function PassageSearch({ subject, collection }: { subject: string; collection: string }) {
  const initial: SearchState = { kind: "idle" };
  const [state, action, pending] = useActionState(findPassages.bind(null, subject, collection), initial);
  const [query, setQuery] = useState("");
  return <section aria-label="Passage search" className="mt-6 rounded-xl border border-stone-300 bg-white/60 p-5 sm:p-7">
    <form action={action} role="search">
      <label htmlFor="passage-query" className="font-serif text-2xl">Search this collection</label>
      <p id="search-help" className="mt-1 text-sm text-stone-600">Enter keywords to find up to 10 passages containing all terms.</p>
      <div className="mt-3 flex flex-wrap gap-3">
        <input id="passage-query" type="search" name="query" required maxLength={200}
          aria-describedby="search-help" value={query} onChange={event => setQuery(event.target.value)}
          className="min-w-0 flex-auto rounded-md border border-stone-400 bg-white px-3 py-2" />
        <button disabled={pending} className="rounded-md bg-emerald-900 px-4 py-2 font-medium text-white disabled:opacity-60">
          {pending ? "Searching…" : "Search"}
        </button>
      </div>
    </form>
    {state.kind === "error" && <p role="alert" className="mt-4">{state.message}</p>}
    {state.kind === "results" && <>
      <p role="status" className="mt-4 text-sm">{state.items.length
        ? `Showing ${state.items.length} matching ${state.items.length === 1 ? "passage" : "passages"} for “${state.query}”.`
        : `No matching passages for “${state.query}”. Try fewer keywords or check that your upload has finished processing.`}</p>
      <ol className="divide-y divide-stone-200">
        {state.items.map(hit => <li key={hit.passage_id} className="py-3">
          <p className="break-words font-medium">{hit.citation_url ?? hit.filename} · {hit.page_number !== null ? `Page ${hit.page_number}` : hit.start_line === hit.end_line
            ? `Line ${hit.start_line}` : `Lines ${hit.start_line}–${hit.end_line}`}</p>
          <blockquote className="mt-2 whitespace-pre-wrap break-words">{hit.body}</blockquote>
        </li>)}
      </ol>
    </>}
  </section>;
}
