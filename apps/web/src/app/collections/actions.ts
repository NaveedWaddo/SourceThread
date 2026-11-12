"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireSameOrigin } from "@/lib/auth";
import { access, save } from "@/lib/collections";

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
