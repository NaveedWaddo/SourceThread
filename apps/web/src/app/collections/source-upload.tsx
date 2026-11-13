"use client";

import { useActionState } from "react";
import { addSource } from "./actions";
import { SubmitButton } from "./submit-button";
import { uploadHelp, uploadLimit } from "@/lib/upload-limit";

export function SourceUpload({ collection, subject }: { collection: string; subject: string }) {
  const [error, submit] = useActionState(addSource.bind(null, subject, collection), "");
  return <form action={submit} className="space-y-3">
    <label htmlFor="source-file" className="block font-medium">Upload a document</label>
    <p id="source-help" className="text-sm text-stone-600">{uploadHelp}</p>
    <input id="source-file" name="source" type="file" accept=".txt,.pdf,text/plain,application/pdf" required
      aria-describedby="source-help" className="block max-w-full text-sm" onChange={event => {
        const file = event.currentTarget.files?.[0];
        event.currentTarget.setCustomValidity(file && file.size > uploadLimit(file.name) ? uploadHelp : "");
      }} />
    <SubmitButton label="Upload file" />
    {error && <p role="alert" className="text-sm">{error}</p>}
  </form>;
}
