import Link from "next/link";
import { access, list, open, type Access, type Problem } from "@/lib/collections";
import { saveCollection } from "./actions";
import { signOut } from "@/app/auth/actions";
import { SubmitButton } from "./submit-button";
import { SourceUpload } from "./source-upload";
import { PassageSearch } from "./passage-search";
import { listSources, sourceStatus } from "@/lib/sources";

export const dynamic = "force-dynamic";
export const metadata = { title: "Private collections | SourceThread" };

const link = "font-medium text-emerald-900 underline underline-offset-4";
const panel = "mt-6 rounded-xl border border-stone-300 bg-white/60 p-5 sm:p-7";
const messages = {
  uploaded: "File saved to this collection.",
  tooLarge: "Choose a file up to 256 KiB.",
  invalidFile: "Choose a UTF-8 .txt file.",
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
  return <>
    <Link className={link} href="/collections">Back to collections</Link>
    <h2 className="mt-6 break-words font-serif text-3xl">{result.data.name}</h2>
    <NameForm subject={session.subject} collection={result.data} />
    <PassageSearch key={session.subject + id} subject={session.subject} collection={id} />
    <section className={panel} aria-labelledby="sources-heading">
      <h2 id="sources-heading" className="mb-5 font-serif text-2xl">Sources</h2>
      <SourceUpload subject={session.subject} collection={id} />
      {!sources.ok ? <Failure problem={sources.problem} /> : <>
        {sources.data.items.length ? <ul className="mt-5 divide-y divide-stone-200">
          {sources.data.items.map(source => <li key={source.id} className="py-3">
            <span className="break-all">{source.filename}</span>
            <p className="text-sm text-stone-600">
              {source.status === "ready"
                ? `${source.passage_count} ${source.passage_count === 1 ? "passage" : "passages"} extracted`
                : sourceStatus[source.status]} · {source.byte_size} bytes
            </p>
          </li>)}
        </ul> : <p className="mt-5">{before ? "No older sources." : "No files uploaded yet."}</p>}
        <nav className="mt-3 flex gap-4" aria-label="Source pages">
          {before && <Link className={link} href={"/collections?open=" + id}>Newest sources</Link>}
          {sources.data.next_before && <Link className={link} href={"/collections?open=" + id + "&before=" + sources.data.next_before}>Older sources</Link>}
        </nav>
      </>}
    </section>
  </>;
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
  return <main className="mx-auto min-h-svh max-w-3xl px-6 py-10 sm:py-14">
    <nav className="flex justify-between text-sm">
      <Link href="/" className={link}>SourceThread</Link>
      {session.kind === "authenticated" && (
        <form action={signOut}><button className={link}>Sign out</button></form>
      )}
    </nav>
    <h1 className="mb-6 mt-12 font-serif text-4xl">Private collections</h1>
    {notice && <p role="status">{notice}</p>}
    {content}
  </main>;
}
