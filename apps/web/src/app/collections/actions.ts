"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireSameOrigin } from "@/lib/auth";
import { access, save } from "@/lib/collections";
import { uploadSource } from "@/lib/sources";
import { MAX_TEXT_BYTES } from "@/lib/upload-limit";
import { searchPassages, type SearchState } from "@/lib/passage-search";

export async function findPassages(
  expectedSubject: string, id: string, _previous: SearchState, form: FormData,
): Promise<SearchState> {
  await requireSameOrigin();
  const session = await access();
  if (session.kind !== "authenticated") redirect("/collections?notice=" + session.kind);
  if (session.subject !== expectedSubject) redirect("/collections?notice=changed");
  const input = form.get("query");
  const query = typeof input === "string" ? input.trim() : "";
  const invalid = "Enter up to 200 characters, including a letter or number.";
  if (!query || query.length > 200) return { kind: "error", message: invalid };
  const result = await searchPassages(session, id, query);
  if (!result.ok) {
    if (result.problem === "missing" || result.problem === "signin") redirect("/collections?notice=" + result.problem);
    return { kind: "error", message: result.problem === "invalid" ? invalid : "Search is unavailable. Try again." };
  }
  return { kind: "results", query, items: result.data.items };
}

export async function addSource(expectedSubject: string, id: string, _previous: string, form: FormData) {
  await requireSameOrigin();
  const session = await access();
  if (session.kind !== "authenticated") redirect("/collections?notice=" + session.kind);
  if (session.subject !== expectedSubject) redirect("/collections?notice=changed");
  const file = form.get("source");
  if (!(file instanceof File) || !file.name.toLowerCase().endsWith(".txt") || !file.size) {
    return "Choose a nonempty .txt file.";
  }
  if (file.size > MAX_TEXT_BYTES) return "Choose a file up to 256 KiB.";
  const result = await uploadSource(session, id, file);
  if (!result.ok) {
    if (result.problem === "signin" || result.problem === "missing") redirect("/collections?notice=" + result.problem);
    if (result.problem === "invalidFile") return "Choose a nonempty UTF-8 plain-text file with a valid .txt filename.";
    if (result.problem === "tooLarge") return "Choose a file up to 256 KiB.";
    return "Could not confirm the upload. You can retry the same file.";
  }
  revalidatePath("/collections");
  redirect("/collections?open=" + id + "&notice=uploaded");
}

export async function saveCollection(expectedSubject: string, id: string | null, form: FormData) {
  await requireSameOrigin();
  const session = await access();
  if (session.kind !== "authenticated") redirect("/collections?notice=" + session.kind);
  // A form left open across an account switch must be reloaded before it can change data.
  if (session.subject !== expectedSubject) redirect("/collections?notice=changed");
  const input = form.get("name");
  if (typeof input !== "string" || !input.trim() || input.length > 120) {
    redirect("/collections?notice=invalid");
  }
  const result = await save(session, input.trim(), id);
  if (!result.ok) redirect("/collections?notice=" + result.problem);
  revalidatePath("/collections");
  redirect("/collections?open=" + result.data.id);
}
