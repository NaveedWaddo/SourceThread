import Link from "next/link";
import { notFound } from "next/navigation";
import { ConnectionCheck } from "./connection-check";

export default function ConnectionPage() {
  if (process.env.NODE_ENV !== "development") notFound();

  return (
    <main className="mx-auto max-w-2xl px-6 py-16">
      <Link href="/" className="text-sm text-emerald-900 underline underline-offset-4">Back to SourceThread</Link>
      <p className="mt-12 text-xs font-semibold uppercase tracking-widest text-stone-500">Development tools</p>
      <h1 className="mt-3 font-serif text-4xl tracking-tight">Check the connection</h1>
      <p className="mt-4 leading-relaxed text-stone-600">
        Confirm that this web app can reach the API and its database is ready.
        Checks run only when you press the button.
      </p>
      <ConnectionCheck />
    </main>
  );
}
