"use server";

import { redirect } from "next/navigation";
import { accountRequest, clearSession, readToken, requireSameOrigin, storeSession } from "@/lib/auth";

export type Mode = "login" | "register" | "recover";
export type FormResult = { error?: string; recoveryCode?: string };

export async function submitAccount(mode: Mode, _previous: FormResult, form: FormData): Promise<FormResult> {
  await requireSameOrigin();
  if (mode !== "login" && mode !== "register" && mode !== "recover") {
    return { error: "Unknown account action." };
  }
  const username = form.get("username");
  const password = form.get("password");
  if (typeof username !== "string" || typeof password !== "string") {
    return { error: "Enter your username and password." };
  }
  const body: Record<string, string> = { username, password };
  if (mode === "recover") {
    const code = form.get("code");
    if (typeof code !== "string") return { error: "Enter your recovery code." };
    body.recovery_code = code.trim();
  }
  try {
    const response = await accountRequest(`/auth/${mode}`, mode === "login" ? await readToken() : undefined, body);
    if (response.status === 429) return { error: "Too many attempts. Try again in five minutes." };
    if (response.status === 409) return { error: "That username is unavailable." };
    if (response.status === 401) {
      return { error: mode === "recover" ? "Invalid username or recovery code." : "Invalid username or password." };
    }
    if (response.status === 422) return { error: "Check the username, password length, and any recovery code." };
    if (!response.ok) return { error: "Account service is temporarily unavailable." };
    const grant = await response.json();
    if (mode !== "login") {
      if (typeof grant?.recovery_code !== "string") return { error: "Unable to read the recovery code." };
      return { recoveryCode: grant.recovery_code };
    }
    if (typeof grant?.token !== "string" || !Number.isInteger(grant.expires_in) || grant.expires_in <= 0) {
      return { error: "Unable to start the session." };
    }
    await storeSession(grant.token, grant.expires_in);
  } catch {
    return { error: "Unable to reach the account service. Try again." };
  }
  redirect("/collections");
}

export async function signOut() {
  await requireSameOrigin();
  const token = await readToken();
  if (token) {
    let revoked = false;
    try {
      revoked = (await accountRequest("/auth/logout", token)).ok;
    } catch { /* Keep the cookie so the user can retry revoking the session. */ }
    if (!revoked) redirect("/collections?notice=logout");
  }
  await clearSession();
  redirect("/auth/login");
}
