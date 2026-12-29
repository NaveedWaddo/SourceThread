"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireSameOrigin } from "@/lib/auth";
import { access, isId } from "@/lib/collections";
import { memoryRequest } from "@/lib/memory-api";

type Action = "enable" | "disable" | "add" | "edit" | "remove";

export async function changeMemory(subject: string, action: Action, id: string | null, form: FormData) {
  await requireSameOrigin();
  const session = await access();
  if (session.kind !== "authenticated") redirect("/auth/login");
  if (session.subject !== subject) redirect("/collections?notice=changed");
  let path = "", method = "PUT", payload: object | undefined;
  if (action === "enable" || action === "disable") {
    payload = { enabled: action === "enable" };
  } else if (action === "remove" && isId(id)) {
    path = "/notes/" + id;
    method = "DELETE";
  } else if (action === "add" || (action === "edit" && isId(id))) {
    const kind = form.get("kind"), body = form.get("body");
    if ((kind !== "preference" && kind !== "background") || typeof body !== "string") {
      redirect("/memory?notice=invalid");
    }
    path = action === "add" ? "/notes" : "/notes/" + id;
    method = action === "add" ? "POST" : "PUT";
    payload = { kind, body };
  } else redirect("/memory?notice=invalid");
  const response = await memoryRequest(session, path, method, payload).catch(() => null);
  if (response?.status === 401) redirect("/auth/login");
  if (response?.status === 422) redirect("/memory?notice=invalid");
  if (response?.status === 409) redirect("/memory?notice=full");
  if (!response?.ok) redirect("/memory?notice=error");
  revalidatePath("/memory");
  redirect("/memory?notice=" + action);
}
