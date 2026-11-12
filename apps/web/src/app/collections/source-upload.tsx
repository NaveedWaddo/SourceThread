"use client";

import { useActionState } from "react";
import { addSource } from "./actions";
import { SubmitButton } from "./submit-button";
import { MAX_TEXT_BYTES } from "@/lib/upload-limit";

export function SourceUpload({ collection, subject }: { collection: string; subject: string }) {
  const [error, submit] = useActionState(addSource.bind(null, subject, collection), "");
  return <form action={submit} className="space-y-3">
    <label htmlFor="source-file" className="block font-medium">Upload a text file</label>
    <p id="source-help" className="text-sm text-stone-600">UTF-8 .txt, up to 256 KiB.</p>
    <input id="source-file" name="source" type="file" accept=".txt,text/plain" required
      aria-describedby="source-help" className="block max-w-full text-sm" onChange={event => {
        const size = event.currentTarget.files?.[0]?.size ?? 0;
        event.currentTarget.setCustomValidity(size > MAX_TEXT_BYTES ? "Choose a file up to 256 KiB." : "");
      }} />
    <SubmitButton label="Upload file" />
    {error && <p role="alert" className="text-sm">{error}</p>}
  </form>;
}
