import Link from "next/link";
import { redirect } from "next/navigation";
import { access } from "@/lib/collections";
import { isMemorySettings, type Note } from "@/lib/memory";
import { memoryRequest } from "@/lib/memory-api";
import { SubmitButton } from "../collections/submit-button";
import { changeMemory } from "./actions";

export const metadata = { title: "Account memory | SourceThread" };
const notices = {
  enable: "Memory is on for new questions.", disable: "Memory is off. Your saved notes are still here.",
  add: "Note saved.", edit: "Note updated.", remove: "Note deleted.",
  invalid: "Enter a single line of 1–240 characters and choose a category.",
  full: "Delete a note to make room for another.", error: "Could not confirm the change. Check your notes before retrying.",
};
const field = "mt-1 block w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-base";
const card = "rounded-2xl border border-stone-200 bg-white p-5";

function NoteForm({ subject, note }: { subject: string; note?: Note }) {
  return <form className="mt-4 space-y-4 text-sm" action={changeMemory.bind(null, subject, note ? "edit" : "add", note?.id ?? null)}>
    <label className="block font-medium">Category
      <select name="kind" defaultValue={note?.kind ?? "preference"} className={field}>
        <option value="preference">Answer preference</option>
        <option value="background">My background</option>
      </select>
    </label>
    <label className="block font-medium">Note <span className="font-normal text-stone-500">· Up to 240 characters</span>
      <input name="body" required autoComplete="off" pattern=".{1,240}" title="Enter 1–240 characters"
        defaultValue={note?.body} placeholder="Explain trade-offs in plain language." className={field} />
    </label>
    <SubmitButton label={note ? "Save changes" : "Save note"} />
  </form>;
}

export default async function MemoryPage({ searchParams }: { searchParams: Promise<{ notice?: string }> }) {
  const [session, { notice }] = await Promise.all([access(), searchParams]);
  if (session.kind === "signin") redirect("/auth/login");
  const response = session.kind === "authenticated" ? await memoryRequest(session).catch(() => null) : null;
  if (response?.status === 401) redirect("/auth/login");
  const data: unknown = response?.ok ? await response.json().catch(() => null) : null;
  const back = <Link href="/collections" className="text-sm font-medium text-emerald-900 underline">← Collections</Link>;
  if (session.kind !== "authenticated" || !isMemorySettings(data)) {
    return <main className="mx-auto max-w-2xl space-y-5 p-8">{back}<p role="alert">Memory settings are unavailable. Reload to try again.</p></main>;
  }
  const message = typeof notice === "string" && Object.hasOwn(notices, notice) ? notices[notice as keyof typeof notices] : null;
  return <main className="mx-auto max-w-2xl space-y-6 px-5 py-10 text-stone-900">
    {back}
    <header className="space-y-3">
      <h1 className="font-serif text-4xl">Account memory</h1>
      <p>Help SourceThread tailor explanations across your conversations and collections. Only notes you add here are saved as memory.</p>
    </header>
    <section className="space-y-3 rounded-2xl bg-emerald-50 p-5 text-emerald-950">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-semibold">Memory is {data.enabled ? "on" : "off"}</h2>
        <form action={changeMemory.bind(null, session.subject, data.enabled ? "disable" : "enable", null)}>
          <SubmitButton label={data.enabled ? "Turn off memory" : "Turn on memory"} />
        </form>
      </div>
      <p className="text-sm leading-6">When on, all saved notes go to the selected model provider when it writes an answer. Your documents still supply the evidence. Keep secrets out of notes.</p>
      <p className="text-sm leading-6">Turning memory off keeps notes for later. Deleting a note removes it from future use. Neither action erases existing answers or recalls requests already sent.</p>
    </section>
    {message && <p role="status" className="rounded-lg bg-stone-100 p-3 text-sm">{message}</p>}
    <section className="space-y-3" aria-labelledby="notes-heading">
      <h2 id="notes-heading" className="font-semibold">Saved notes · {data.items.length} of {data.limit}</h2>
      {!data.items.length && <p className="text-sm text-stone-600">Add a preference or a little background, such as “I work with PostgreSQL.”</p>}
      {data.items.map(note => <article className={card} key={note.id}>
        <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-800">{note.kind === "background" ? "My background" : "Answer preference"}</h3>
        <p className="my-3 break-words">{note.body}</p>
        <details className="text-sm"><summary className="cursor-pointer font-medium">Edit note</summary>
          <NoteForm subject={session.subject} note={note} />
        </details>
        <details className="mt-3 text-sm"><summary className="cursor-pointer text-red-800">Delete note</summary>
          <form action={changeMemory.bind(null, session.subject, "remove", note.id)} className="mt-3">
            <SubmitButton label="Confirm deletion" />
          </form>
        </details>
      </article>)}
      {data.items.length < data.limit && <div className={card}>
        <h3 className="font-semibold">Add a note</h3><NoteForm subject={session.subject} />
      </div>}
    </section>
  </main>;
}
