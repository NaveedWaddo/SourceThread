import { active, isRun, type Run } from "./questions.ts";
import { QuestionRequestError } from "./question-requests.ts";

/** One bounded connection. Reconnects receive a fresh snapshot, never resubmit a question. */
export async function readQuestionStream(
  url: string, scope: { collection: string; conversation: string; run: string },
  signal: AbortSignal, onRun: (run: Run) => void,
): Promise<boolean> {
  const response = await fetch(url, { cache: "no-store", headers: { Accept: "text/event-stream" },
    signal: AbortSignal.any([signal, AbortSignal.timeout(50_000)]) });
  if (!response.ok) throw new QuestionRequestError(response.status);
  if (!response.body || !response.headers.get("content-type")?.startsWith("text/event-stream")) {
    await response.body?.cancel();
    throw new Error("Invalid live update response.");
  }
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return false;
      signal.throwIfAborted();
      buffer += decoder.decode(value, { stream: true });
      if (buffer.length > 262144) throw new Error("Live update exceeded its size limit.");
      // Accept LF and CRLF boundaries, including boundaries split between network chunks.
      let boundary: RegExpExecArray | null;
      while ((boundary = /\r?\n\r?\n/.exec(buffer)) !== null) {
        const frame = buffer.slice(0, boundary.index);
        buffer = buffer.slice(boundary.index + boundary[0].length);
        const lines = frame.split(/\r?\n/);
        const event = lines.find(line => line.startsWith("event:"))?.slice(6).trim();
        const data = lines.filter(line => line.startsWith("data:")).map(line => line.slice(5).replace(/^ /, "")).join("\n");
        if (!event || !data) continue; // Heartbeat comments carry no application data.
        const parsed: unknown = JSON.parse(data);
        if (event === "unavailable") {
          const status = typeof parsed === "object" && parsed !== null && "status" in parsed ? parsed.status : 503;
          throw new QuestionRequestError(status === 401 || status === 404 ? status : 503);
        }
        if (event !== "run" || !isRun(parsed) || parsed.id !== scope.run
          || parsed.collection_id !== scope.collection || parsed.conversation_id !== scope.conversation) {
          throw new Error("Invalid live question update.");
        }
        onRun(parsed);
        if (!active(parsed.status)) return true;
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
