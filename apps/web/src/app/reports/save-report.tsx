"use client";

import { useActionState } from "react";
import Link from "next/link";
import { saveReport } from "./actions";
import { suggestedReportTitle, type SaveReportState } from "@/lib/report-contracts";
import { ReportTitleInput } from "./title-input";

export function SaveReport({ subject, collection, run, question }: {
  subject: string; collection: string; run: string; question: string;
}) {
  const [state, action, pending] = useActionState<SaveReportState, FormData>(saveReport.bind(null, subject, collection, run), {});
  if (state.id) return <p className="mt-4 text-sm" role="status">Report saved. <Link className="underline" href={`/reports?collection=${collection}&open=${state.id}`}>Open report</Link></p>;
  return <details className="mt-4 border-t border-stone-200 pt-3 text-sm">
    <summary className="cursor-pointer font-medium">Save as report</summary>
    <form action={action} className="mt-3 space-y-2">
      <label className="block">Report title
        <ReportTitleInput defaultValue={suggestedReportTitle(question)}
          className="mt-1 block w-full rounded border border-stone-400 bg-white px-3 py-2" />
      </label>
      <p className="text-xs text-stone-500">Saves this answer with its citations. Uses no additional question. Source changes can invalidate it.</p>
      <button disabled={pending} className="rounded bg-emerald-900 px-3 py-2 text-white disabled:opacity-50">{pending ? "Saving…" : "Save report"}</button>
      {state.error && <p role="alert">{state.error}</p>}
    </form>
  </details>;
}
