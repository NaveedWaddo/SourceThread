import Link from "next/link";
import { access, isId, request } from "@/lib/collections";
import { isReportDetail, isReportPage } from "@/lib/report-contracts";
import { RunAnswer } from "../collections/run-answer";
import { SubmitButton } from "../collections/submit-button";
import { manageReport } from "./actions";
import { ReportTitleInput } from "./title-input";

export default async function ReportsPage({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [session, query] = await Promise.all([access(), searchParams]);
  const collection = query.collection;
  const shell = "mx-auto min-h-svh max-w-3xl space-y-6 px-5 py-10";
  if (session.kind !== "authenticated") return <main className={shell}>
    <h1 className="text-3xl">Saved reports</h1><p>{session.kind === "signin" ? "Sign in to view your private reports." : "Sign-in is unavailable. Try again."}</p>
    <Link href="/auth/login" className="underline">Sign in</Link>
  </main>;
  if (!isId(collection) || (query.open !== undefined && !isId(query.open)) || (query.before !== undefined && !isId(query.before))) {
    return <main className={shell}><p>Select a collection to view its reports.</p><Link href="/collections" className="underline">Collections</Link></main>;
  }
  const base = `/reports?collection=${collection}`;
  const notice = { invalid: "Enter a title of 1–120 characters.", error: "The change could not be confirmed. Reload and try again.", renamed: "Report renamed.", deleted: "Report deleted. The conversation answer is still available." };
  const message = typeof query.notice === "string" && Object.hasOwn(notice, query.notice) ? notice[query.notice as keyof typeof notice] : null;
  let content;
  if (isId(query.open)) {
    const result = await request(session, `/${collection}/reports/${query.open}`, isReportDetail);
    if (!result.ok || result.data.run.collection_id !== collection) content = <p role="alert">Report unavailable. It may have been removed, or the service is unavailable.</p>;
    else {
      const report = result.data;
      content = <section className="space-y-5">
        <h2 className="break-words font-serif text-3xl">{report.title}</h2>
        <p className="text-sm text-stone-500">Saved {new Date(report.created_at).toISOString().slice(0, 10)} · Private to your account</p>
        <details><summary className="cursor-pointer">Rename report</summary>
          <form action={manageReport.bind(null, session.subject, collection, report.id, "rename")} className="mt-3 flex flex-wrap items-end gap-3">
            <label>Title<ReportTitleInput defaultValue={report.title} className="ml-3 rounded border border-stone-400 px-3 py-2" /></label>
            <SubmitButton label="Save title" />
          </form>
        </details>
        <details><summary className="cursor-pointer">Delete report</summary>
          <form action={manageReport.bind(null, session.subject, collection, report.id, "delete")} className="mt-3 space-y-2">
            <p>Delete this saved report? The original conversation answer remains.</p><SubmitButton label="Confirm deletion" />
          </form>
        </details>
        {report.run.status !== "completed" && <p role="status" className="rounded bg-amber-50 p-3">This report is unavailable because its evidence changed. Ask a new question in the collection and save its answer.</p>}
        <RunAnswer run={report.run} />
      </section>;
    }
  } else {
    const result = await request(session, `/${collection}/reports${query.before ? `?before=${query.before}` : ""}`, isReportPage);
    content = !result.ok ? <p role="alert">Could not load reports. Reload to try again.</p> : <>
      <p className="text-sm text-stone-600">Save useful answers from this collection. Reports use the original citations and become unavailable if their evidence changes.</p>
      {result.data.items.length ? <ul className="divide-y divide-stone-200">{result.data.items.map(report => <li key={report.id} className="py-4">
        <Link className="break-words font-medium text-emerald-900 underline" href={`${base}&open=${report.id}`}>{report.title}</Link>
      </li>)}</ul> : <p>{query.before ? "No older reports." : "No saved reports yet. Open an answered question and choose Save as report."}</p>}
      <nav className="flex gap-5" aria-label="Report pages">
        {query.before && <Link className="underline" href={base}>Newest reports</Link>}
        {result.data.next_before && <Link className="underline" href={`${base}&before=${result.data.next_before}`}>Older reports</Link>}
      </nav>
    </>;
  }
  return <main className={shell}>
    <nav className="flex flex-wrap gap-5"><Link className="underline" href={`/collections?open=${collection}`}>Back to collection</Link>{query.open && <Link className="underline" href={base}>All reports</Link>}</nav>
    <h1 className="font-serif text-4xl">Saved reports</h1>
    {message && <p role="status">{message}</p>}{content}
  </main>;
}
