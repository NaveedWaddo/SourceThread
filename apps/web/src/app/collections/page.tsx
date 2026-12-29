import Link from "next/link";
import { access, list, open, type Access, type Problem } from "@/lib/collections";
import { addPage, changeSource, saveCollection } from "./actions";
import { signOut } from "@/app/auth/actions";
import { SubmitButton } from "./submit-button";
import { SourceUpload } from "./source-upload";
import { PassageSearch } from "./passage-search";
import { Questions } from "./questions";
import { listSources, sourceStatus } from "@/lib/sources";

export const dynamic = "force-dynamic";
export const metadata = { title: "Private collections | SourceThread" };

const link = "font-medium text-emerald-900 underline underline-offset-4";
const panel = "mt-6 rounded-xl border border-stone-300 bg-white/60 p-5 sm:p-7";
const messages = {
  pageSaved: "Page saved to the collection.",
  invalidUrl: "Enter a public HTTP or HTTPS page URL.",
  scheduled: "Source queued for processing.",
  removed: "Source and its searchable passages removed.",
  sourceChanged: "The source status changed. Check the available actions below.",
  uploaded: "File saved to this collection.",
  tooLarge: "Choose a .txt up to 256 KiB or a PDF up to 4 MiB.",
  invalidFile: "Choose a UTF-8 text file or a text-based PDF.",
  unavailable: "Collections are temporarily unavailable. Try again shortly.",
  missing: "Collection not found.",
  invalid: "Check the collection name or return to your collection list.",
  changed: "Your account changed. Your current collections are shown below.",
  logout: "Sign-out could not be confirmed. Please try again.",
};

function SignIn() {
  return <section className={panel}>
    <p>Sign in to open your private collections.</p>
    <div className="mt-4 flex gap-5">
      <Link className={link} href="/auth/login">Sign in</Link>
      <Link className={link} href="/auth/register">Create account</Link>
    </div>
  </section>;
}

function Failure({ problem }: { problem: Problem }) {
  if (problem === "signin") return <SignIn />;
  return <section className={panel} role="alert">
    <p>{messages[problem]}</p>
    <Link className={link} href="/collections">Return to collections</Link>
  </section>;
}

function NameForm({ subject, collection }: {
  subject: string; collection?: { id: string; name: string };
}) {
  return <form action={saveCollection.bind(null, subject, collection?.id ?? null)} className={panel}>
    <label htmlFor="name" className="block font-medium">
      {collection ? "Rename collection" : "New collection"}
    </label>
    <div className="mt-3 flex flex-wrap gap-3">
      <input id="name" name="name" required maxLength={120} defaultValue={collection?.name}
        placeholder="Collection name" className="min-w-0 flex-auto rounded-md border border-stone-400 bg-white px-3 py-2" />
      <SubmitButton label={collection ? "Save name" : "Create collection"} />
    </div>
  </form>;
}

async function Library({ session, before }: { session: Access; before?: string }) {
  const result = await list(session, before);
  if (!result.ok) return <Failure problem={result.problem} />;
  const { items, next_before } = result.data;
  return <>
    <NameForm subject={session.subject} />
    <section className={panel} aria-label="Your collections">
      {items.length ? <ul className="divide-y divide-stone-200">
        {items.map(item => <li key={item.id} className="py-3">
          <Link className={link + " break-words"} href={"/collections?open=" + item.id}>
            {item.name}
          </Link>
        </li>)}
      </ul> : <p>{before ? "No older collections." : "Your library is empty. Create your first collection above."}</p>}
      {(before || next_before) && <nav aria-label="Collection pages" className="mt-4 flex gap-6">
        {before && <Link href="/collections" className={link}>Newest collections</Link>}
        {next_before && <Link className={link} href={"/collections?before=" + next_before}>Older collections</Link>}
      </nav>}
    </section>
  </>;
}

async function Detail({ session, id, before }: { session: Access; id: string; before?: string }) {
  const result = await open(session, id);
  if (!result.ok) return <Failure problem={result.problem} />;
  const sources = await listSources(session, id, before);
  const sourceVersion = sources.ok ? sources.data.items.map(s => s.id + s.status + s.indexed_at).join() : "";
  const processing = sources.ok && sources.data.items.some(s => s.status === "queued" || s.status === "processing");
  const documents = <section className="space-y-5 p-5" aria-labelledby="sources-heading">
      <div><h2 id="sources-heading" className="font-semibold text-stone-900">Documents</h2>
        <p className="mt-1 text-xs leading-relaxed text-stone-500">Shared by all conversations in this collection. Each answer cites the passages it used.</p>
      </div>
      <details className="rounded-xl border border-stone-200 bg-white p-3" open={!sources.ok || sources.data.items.length === 0}>
        <summary className="cursor-pointer text-sm font-medium">Add sources</summary>
        <div className="mt-4">
      <SourceUpload subject={session.subject} collection={id} />
      <form action={addPage.bind(null, session.subject, id)} className="mt-6 space-y-2">
        <label htmlFor="page-url" className="block font-medium">Import a public web page</label>
        <input id="page-url" type="url" name="url" required maxLength={2048} placeholder="https://example.com/article"
          className="w-full rounded-md border border-stone-400 bg-white px-3 py-2" />
        <SubmitButton label="Import page" />
      </form>
        </div>
      </details>
      {!sources.ok ? <Failure problem={sources.problem} /> : <>
        {sources.data.items.length ? <ul className="mt-5 divide-y divide-stone-200">
          {sources.data.items.map(source => <li key={source.id} className="py-3">
            <span className="break-all">{source.url ?? source.filename}</span>
            <p className="text-sm text-stone-600">
              {source.status === "ready"
                ? `${source.passage_count} ${source.passage_count === 1 ? "passage" : "passages"} extracted`
                : sourceStatus[source.status]} · {source.byte_size} bytes
            </p>
            {source.failure && <p className="text-sm" role="status">{source.failure}</p>}
            {source.kind === "web" && source.indexed_at && <p className="text-sm text-stone-600">
              Searchable snapshot from {new Date(source.indexed_at).toISOString().replace("T", " ").slice(0, 16)} UTC
            </p>}
            <div className="mt-2 flex flex-wrap items-start gap-4 text-sm">
              {source.status === "failed" && <form action={changeSource.bind(null, session.subject, id, source.id, "retry")}>
                <button className={link}>Retry</button></form>}
              {source.kind === "web" && source.status === "ready" && <form action={changeSource.bind(null, session.subject, id, source.id, "refresh")}>
                <button className={link}>Refresh page</button></form>}
              <details><summary className="cursor-pointer">Delete source</summary>
                <form action={changeSource.bind(null, session.subject, id, source.id, "delete")} className="mt-2">
                  <p>Remove this source and its searchable passages?</p>
                  <button className={link}>Confirm deletion</button>
                </form>
              </details>
            </div>
          </li>)}
        </ul> : <p className="mt-5">{before ? "No older sources." : "No files uploaded yet."}</p>}
        <nav className="mt-3 flex gap-4" aria-label="Source pages">
          {before && <Link className={link} href={"/collections?open=" + id}>Newest sources</Link>}
          {sources.data.next_before && <Link className={link} href={"/collections?open=" + id + "&before=" + sources.data.next_before}>Older sources</Link>}
        </nav>
      </>}
      <details className="border-t border-stone-200 pt-4"><summary className="cursor-pointer text-sm font-medium">Search passages</summary>
        <PassageSearch key={sourceVersion} subject={session.subject} collection={id} />
      </details>
      <details className="border-t border-stone-200 pt-4"><summary className="cursor-pointer text-sm font-medium">Collection settings</summary>
        <NameForm subject={session.subject} collection={result.data} />
      </details>
    </section>;
  return <Questions key={session.subject + id} subject={session.subject} collection={id}
    name={result.data.name} documents={documents} sourceVersion={sourceVersion} processing={processing} />;
}

export default async function CollectionsPage({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [session, query] = await Promise.all([access(), searchParams]);
  const notice = typeof query.notice === "string" && Object.hasOwn(messages, query.notice)
    ? messages[query.notice as keyof typeof messages] : undefined;
  let content;
  if (session.kind === "unavailable") {
    content = <p role="status">Sign-in is currently unavailable.</p>;
  } else if (session.kind === "signin" || query.notice === "signin") {
    content = <SignIn />;
  } else if (typeof query.open === "string") {
    content = <Detail session={session} id={query.open} before={typeof query.before === "string" ? query.before : undefined} />;
  } else {
    content = <Library session={session} before={typeof query.before === "string" ? query.before : undefined} />;
  }
  const workspace = session.kind === "authenticated" && typeof query.open === "string";
  return <main className={workspace ? "mx-auto min-h-svh max-w-[1800px] px-3 py-3 sm:px-5" : "mx-auto min-h-svh max-w-3xl px-6 py-10 sm:py-14"}>
    <nav className="flex items-center justify-between py-2 text-sm">
      <Link href="/" className={link}>SourceThread</Link>
      {session.kind === "authenticated" && (
        <div className="flex items-center gap-5">
          <Link prefetch={false} href="/memory" className={link}>Memory</Link>
          <form action={signOut}><button className={link}>Sign out</button></form>
        </div>
      )}
    </nav>
    <h1 className={workspace ? "sr-only" : "mb-6 mt-12 font-serif text-4xl"}>Private collections</h1>
    {notice && <p role="status" className="my-2 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-900">{notice}</p>}
    {content}
  </main>;
}
