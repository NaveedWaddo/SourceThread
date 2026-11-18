"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireSameOrigin } from "@/lib/auth";
import { access, save } from "@/lib/collections";
import { importWeb, manageSource, uploadSource } from "@/lib/sources";
import { uploadHelp, uploadLimit } from "@/lib/upload-limit";
import { searchPassages, type SearchState } from "@/lib/passage-search";
import type { SourceOperation } from "@/lib/sources";

async function collectionSession(expectedSubject: string) {
  await requireSameOrigin();
  const session = await access();
  if (session.kind !== "authenticated") redirect("/collections?notice=" + session.kind);
  if (session.subject !== expectedSubject) redirect("/collections?notice=changed");
  return session;
}

export async function addPage(subject: string, id: string, form: FormData) {
  const session = await collectionSession(subject);
  const url = form.get("url");
  const dest = "/collections?open=" + encodeURIComponent(id);
  if (typeof url !== "string" || url.length > 2048) redirect(dest + "&notice=invalidUrl");
  const result = await importWeb(session, id, url.trim());
  if (!result.ok) redirect(dest + "&notice=" + (result.problem === "invalid" ? "invalidUrl" : result.problem));
  revalidatePath("/collections");
  redirect(dest + "&notice=pageSaved");
}

export async function changeSource(subject: string, collection: string, id: string, operation: SourceOperation) {
  const session = await collectionSession(subject);
  const result = await manageSource(session, collection, id, operation);
  const dest = "/collections?open=" + encodeURIComponent(collection);
  if (!result.ok) redirect(dest + "&notice=" + (result.problem === "invalid" ? "sourceChanged" : result.problem));
  revalidatePath("/collections");
  redirect(dest + "&notice=" + (operation === "delete" ? "removed" : "scheduled"));
}

export async function findPassages(
  expectedSubject: string, id: string, _previous: SearchState, form: FormData,
): Promise<SearchState> {
  const session = await collectionSession(expectedSubject);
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
  const session = await collectionSession(expectedSubject);
  const file = form.get("source");
  if (!(file instanceof File) || !(/\.(txt|pdf)$/i.test(file.name)) || !file.size) {
    return uploadHelp;
  }
  if (file.size > uploadLimit(file.name)) return uploadHelp;
  const result = await uploadSource(session, id, file);
  if (!result.ok) {
    if (result.problem === "signin" || result.problem === "missing") redirect("/collections?notice=" + result.problem);
    if (result.problem === "invalidFile") return "Choose a nonempty UTF-8 text file or a valid PDF.";
    if (result.problem === "tooLarge") return uploadHelp;
    return "Could not confirm the upload. You can retry the same file.";
  }
  revalidatePath("/collections");
  redirect("/collections?open=" + id + "&notice=uploaded");
}

export async function saveCollection(expectedSubject: string, id: string | null, form: FormData) {
  const session = await collectionSession(expectedSubject);
  const input = form.get("name");
  if (typeof input !== "string" || !input.trim() || input.length > 120) {
    redirect("/collections?notice=invalid");
  }
  const result = await save(session, input.trim(), id);
  if (!result.ok) redirect("/collections?notice=" + result.problem);
  revalidatePath("/collections");
  redirect("/collections?open=" + result.data.id);
}
