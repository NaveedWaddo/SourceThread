import Link from "next/link";

const possibilities = [
  {
    number: "01",
    title: "Gather your sources",
    description: "Bring documents and web pages into a private collection, organized around what matters to you.",
  },
  {
    number: "02",
    title: "Connect the ideas",
    description: "Ask questions, compare perspectives, and explore how your sources fit together.",
  },
  {
    number: "03",
    title: "Follow the evidence",
    description: "Trace answers back to their sources, so you can check the details for yourself.",
  },
];

export default function Home() {
  return (
    <div className="mx-auto flex min-h-svh max-w-6xl flex-col px-6 sm:px-10 lg:px-14">
      <header className="flex items-center justify-between gap-4 border-b border-stone-300/70 py-7">
        <Link className="wordmark focus-visible:outline-2 focus-visible:outline-offset-8 focus-visible:outline-emerald-800" href="/" aria-label="SourceThread home">
          <span className="brand-mark" aria-hidden="true">s</span>
          SourceThread
        </Link>
        <span className="text-right text-xs font-medium tracking-wide text-stone-600 sm:text-sm">A private knowledge workspace</span>
      </header>

      <main className="flex-1 pb-16 pt-16 sm:pt-24">
        <div className="mb-8 inline-flex items-center gap-2 rounded-full border border-emerald-900/15 bg-emerald-50 px-3 py-1.5 text-xs font-semibold tracking-wide text-emerald-900">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-700" aria-hidden="true" />
          WORKSPACE IN DEVELOPMENT
        </div>
        <h1 className="max-w-3xl font-serif text-5xl leading-[1.08] tracking-tight text-stone-900 sm:text-7xl">
          Make sense of<br />
          <span className="text-emerald-900">what you know.</span>
        </h1>
        <p className="mt-7 max-w-xl text-lg leading-relaxed text-stone-600">
          A place to bring your sources together, explore questions, and find answers you can verify.
        </p>
        <p className="mt-5 max-w-xl text-sm leading-relaxed text-stone-600">
          Your workspace is taking shape. Accounts, document uploads, and conversations are coming later.
        </p>

        <section className="mt-16 border-t border-stone-300/70 pt-6 sm:mt-20" aria-labelledby="planned-heading">
          <h2 id="planned-heading" className="text-xs font-semibold uppercase tracking-[0.16em] text-stone-500">What we&apos;re building toward</h2>
          <div className="mt-7 grid gap-9 sm:grid-cols-3 sm:gap-8">
            {possibilities.map((item) => (
              <article key={item.number}>
                <span className="font-mono text-xs text-emerald-800">{item.number}</span>
                <h3 className="mt-3 text-lg font-semibold tracking-tight text-stone-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-stone-600">{item.description}</p>
              </article>
            ))}
          </div>
        </section>
      </main>

      <footer className="flex flex-wrap justify-between gap-3 border-t border-stone-300/70 py-6 text-xs text-stone-500">
        <span>SourceThread</span>
        {process.env.NODE_ENV === "development" && (
          <Link href="/dev/connection" className="underline underline-offset-4">Check API connection</Link>
        )}
        <span>Your knowledge, connected.</span>
      </footer>
    </div>
  );
}
