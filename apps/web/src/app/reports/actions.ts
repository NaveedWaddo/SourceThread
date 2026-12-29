"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireSameOrigin } from "@/lib/auth";
import { access, isId, request } from "@/lib/collections";
import { isReport, normalizeReportTitle, validReportTitle, type SaveReportState } from "@/lib/report-contracts";

async function reportSession(subject: string) {
  await requireSameOrigin();
  const session = await access();
  if (session.kind !== "authenticated") redirect("/auth/login");
  if (session.subject !== subject) redirect("/collections?notice=changed");
  return session;
}

export async function saveReport(subject: string, collection: string, run: string,
  _previous: SaveReportState, form: FormData): Promise<SaveReportState> {
  const session = await reportSession(subject);
  const title = form.get("title");
  if (!isId(collection) || !isId(run) || !validReportTitle(title)) {
    return { error: "Enter a title of 1–120 characters." };
  }
  const result = await request(session, `/${collection}/questions/${run}/report`, isReport, { method: "POST", title: normalizeReportTitle(title) });
  if (!result.ok) return { error: result.problem === "invalid"
    ? "This answer is no longer available to save, or the title is invalid. Reload to check its sources."
    : "Could not confirm the save. Retry safely; an answer is saved only once." };
  revalidatePath("/reports");
  return { id: result.data.id };
}

export async function manageReport(subject: string, collection: string, id: string,
  operation: "rename" | "delete", form: FormData) {
  const session = await reportSession(subject);
  if (!isId(collection) || !isId(id)) redirect("/collections");
  const destination = `/reports?collection=${collection}`;
  const title = form.get("title");
  if (operation !== "rename" && operation !== "delete") redirect(destination);
  if (operation === "rename" && !validReportTitle(title)) {
    redirect(destination + `&open=${id}&notice=invalid`);
  }
  const result = operation === "delete"
    ? await request(session, `/${collection}/reports/${id}`, (value): value is null => value === null, { method: "DELETE" })
    : await request(session, `/${collection}/reports/${id}`, isReport, { method: "PATCH", title: normalizeReportTitle(String(title)) });
  if (!result.ok) redirect(destination + `&open=${id}&notice=error`);
  revalidatePath("/reports");
  redirect(destination + (operation === "rename" ? `&open=${id}&notice=renamed` : "&notice=deleted"));
}
