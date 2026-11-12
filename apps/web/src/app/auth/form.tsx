"use client";

import { useActionState } from "react";
import Link from "next/link";
import { submitAccount, type Mode } from "./actions";

const labels = { login: "Sign in", register: "Create account", recover: "Reset password" };
const field = "block w-full rounded-md border border-stone-400 bg-white px-3 py-2";
const link = "text-emerald-900 underline underline-offset-4";

export function AccountForm({ mode }: { mode: Mode }) {
  const [state, submit, pending] = useActionState(submitAccount.bind(null, mode), {});
  if (state.recoveryCode) {
    return <section className="mt-10 space-y-4">
      <h1 className="font-serif text-3xl">Save your recovery code</h1>
      <p>Store this code in your password manager. You’ll need it to reset your password.</p>
      <code className="block select-all break-all rounded border bg-white p-3">{state.recoveryCode}</code>
      <Link className={link} href="/auth/login">Continue to sign in</Link>
    </section>;
  }
  return <>
    <h1 className="mb-6 mt-10 font-serif text-3xl">{labels[mode]}</h1>
    <form action={submit} className="space-y-4">
      <label className="block">Username
        <input className={field} name="username" autoComplete="username" autoCapitalize="none"
          required minLength={3} maxLength={64} spellCheck={false} />
      </label>
      {mode === "register" && <p className="text-sm">Use 3–64 letters, numbers, dots, underscores or hyphens. Start with a letter or number.</p>}
      {mode === "recover" && <label className="block">Recovery code
        <input className={field} name="code" type="password" required autoComplete="off" />
      </label>}
      <label className="block">{mode === "recover" ? "New password" : "Password"}
        <input className={field} name="password" type="password" required maxLength={128}
          minLength={mode === "login" ? 1 : 15} autoComplete={mode === "login" ? "current-password" : "new-password"} />
      </label>
      {mode !== "login" && <p className="text-sm">Use a password or passphrase of 15–128 characters.</p>}
      {state.error && <p role="alert">{state.error}</p>}
      <button disabled={pending} className="rounded-md bg-emerald-900 px-4 py-2 text-white disabled:opacity-60">
        {pending ? "Please wait…" : labels[mode]}
      </button>
    </form>
    <nav className="mt-6 flex flex-wrap gap-4 text-sm">
      {mode !== "login" && <Link href="/auth/login" className={link}>Sign in</Link>}
      {mode !== "register" && <Link href="/auth/register" className={link}>Create account</Link>}
      {mode === "login" && <Link href="/auth/recover" className={link}>Forgot password?</Link>}
    </nav>
  </>;
}
