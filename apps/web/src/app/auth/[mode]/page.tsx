import Link from "next/link";
import { notFound } from "next/navigation";
import { AccountForm } from "../form";

export const dynamic = "force-dynamic";

export default async function AccountPage({ params }: { params: Promise<{ mode: string }> }) {
  const { mode } = await params;
  if (mode !== "login" && mode !== "register" && mode !== "recover") notFound();
  return <main className="mx-auto max-w-md px-6 py-14">
    <Link href="/" className="text-sm text-emerald-900 underline">SourceThread</Link>
    <AccountForm key={mode} mode={mode} />
  </main>;
}
