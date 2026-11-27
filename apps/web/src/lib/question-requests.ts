/** Status-aware failures let the workspace stop polling when access is lost. */
export class QuestionRequestError extends Error {
  readonly status: number;
  constructor(status: number, message?: string) {
    super(status === 401 ? "Your session expired or your account changed. Sign in again to continue."
      : status === 404 ? "This collection or conversation is no longer available. Return to your collections."
      : message ?? "Could not load saved conversations. Retry or reload this page.");
    this.status = status;
  }
  get terminal() { return this.status === 401 || this.status === 404; }
}

export function rejectedSubmission(status: number): boolean {
  // A previous attempt may have succeeded before the session expired. Keep its key
  // through sign-in so retrying cannot create a second question or quota charge.
  return [400, 404, 409, 413, 422, 429].includes(status);
}

export async function readQuestions(url: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(url, { cache: "no-store",
    signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(12_000)]) : AbortSignal.timeout(12_000) });
  if (!response.ok) throw new QuestionRequestError(response.status);
  return response.json();
}
