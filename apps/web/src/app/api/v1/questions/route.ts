import "server-only";
import { access } from "@/lib/collections";
import { requireSameOrigin } from "@/lib/auth";
import { validateApiOrigin } from "@/lib/health/config";
import { isModelId, isQuestionMode, isUuid } from "@/lib/questions";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
const json = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

async function forward(request: Request, mutation: boolean) {
  try {
    if (mutation) await requireSameOrigin();
    const session = await access();
    if (session.kind !== "authenticated") return json({ error: "Sign in to continue." }, session.kind === "signin" ? 401 : 503);
    const params = new URL(request.url).searchParams;
    if (params.get("account") !== session.subject) return json({ error: "Your account changed. Reload this page." }, 401);
    const collection = params.get("collection"), run = params.get("run");
    const conversation = params.get("conversation"), before = params.get("before");
    if (!isUuid(collection) || (run !== null && !isUuid(run))) return json({ error: "Invalid question address." }, 400);
    if ((conversation !== null && !isUuid(conversation)) || (before !== null && !isUuid(before))) return json({ error: "Invalid history address." }, 400);
    const origin = validateApiOrigin(process.env.API_ORIGIN);
    const headers = { Authorization: "Bearer " + session.token, Accept: "application/json" };
    const call = (path: string, init?: RequestInit, streaming = false) => fetch(new URL("/api/v1" + path, origin), {
      ...init, headers: { ...headers, ...init?.headers }, cache: "no-store", redirect: "error",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(streaming ? 45_000 : 10_000)]),
    });
    let response: Response;
    if (mutation && params.get("action") === "cancel") {
      if (!run) return json({ error: "Invalid question address." }, 400);
      response = await call(`/collections/${collection}/questions/${run}/cancel`, { method: "POST" });
    } else if (!mutation && run && params.get("view") === "events") {
      response = await call(`/collections/${collection}/questions/${run}/events`, { headers: { Accept: "text/event-stream" } }, true);
      if (response.ok) {
        if (!response.body || !response.headers.get("content-type")?.startsWith("text/event-stream")) {
          await response.body?.cancel();
          return json({ error: "Live updates are unavailable." }, 503);
        }
        return new Response(response.body, { headers: {
          "Content-Type": "text/event-stream", "Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no",
        } });
      }
    } else if (mutation) {
      if (Number(request.headers.get("content-length") ?? 0) > 20000) return json({ error: "Question too large." }, 413);
      const raw = await request.text();
      if (raw.length > 20000) return json({ error: "Question too large." }, 413);
      const payload: unknown = JSON.parse(raw);
      if (typeof payload !== "object" || payload === null || !("question" in payload) || !("key" in payload)
        || typeof payload.question !== "string" || !isUuid(payload.key)) return json({ error: "Invalid question." }, 400);
      const conversationId = "conversation_id" in payload ? payload.conversation_id : null;
      if (conversationId !== null && !isUuid(conversationId)) return json({ error: "Invalid conversation." }, 400);
      const modelId = "model_id" in payload ? payload.model_id : null;
      if (modelId !== null && !isModelId(modelId)) return json({ error: "Invalid model selection." }, 400);
      const mode = "mode" in payload ? payload.mode : "answer";
      if (!isQuestionMode(mode)) return json({ error: "Invalid question mode." }, 400);
      response = await call(`/collections/${collection}/questions`, { method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": payload.key }, body: JSON.stringify({ question: payload.question, conversation_id: conversationId, model_id: modelId, mode }) });
    } else if (params.get("view") === "models") {
      response = await call("/models");
    } else if (run) {
      response = await call(`/collections/${collection}/questions/${run}`);
    } else if (params.get("view") === "conversations") {
      response = await call(`/collections/${collection}/conversations${before ? `?before=${before}` : ""}`);
    } else if (conversation) {
      response = await call(`/collections/${collection}/conversations/${conversation}/questions${before ? `?before=${before}` : ""}`);
    } else {
      const [allowance, index] = await Promise.all([call("/me/question-allowance"), call(`/collections/${collection}/index`)]);
      if (!allowance.ok || !index.ok) return json({ error: "Cannot load question availability." }, !allowance.ok ? allowance.status : index.status);
      return json({ allowance: await allowance.json(), index: await index.json() });
    }
    if (!response.ok) {
      const messages: Record<number, string> = { 401: "Sign in to continue.", 404: "Question or collection not found.",
        409: "This conversation has an active question, or this submission key was already used. Reload before trying again.", 422: "Check your question and selected model, then refresh model choices. Questions allow at most 4000 characters and 8000 UTF-8 bytes.",
        429: "Daily question allowance reached. It resets at midnight India time." };
      return json({ error: messages[response.status] ?? "The question service is unavailable." }, response.status);
    }
    return json(await response.json(), response.status);
  } catch {
    return json({ error: "Unable to reach the question service. You can retry the same submission safely." }, 503);
  }
}
export function GET(request: Request) { return forward(request, false); }
export function POST(request: Request) { return forward(request, true); }
