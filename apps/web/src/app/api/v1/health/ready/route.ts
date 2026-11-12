import "server-only";
import { forwardReadiness } from "@/lib/health/forward";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: Request): Promise<Response> {
  return forwardReadiness(request, process.env.API_ORIGIN);
}
