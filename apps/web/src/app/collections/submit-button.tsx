"use client";

import { useFormStatus } from "react-dom";

export function SubmitButton({ label }: { label: string }) {
  const { pending } = useFormStatus();
  return <button disabled={pending} className="rounded-md bg-emerald-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
    {pending ? "Saving…" : label}
  </button>;
}
