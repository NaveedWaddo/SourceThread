// Pure validation is testable with Node; only server entry points read process.env.
export function validateApiOrigin(raw: string | undefined): string {
  const candidate = raw === undefined ? "http://127.0.0.1:8000" : raw.trim();
  try {
    const url = new URL(candidate);
    if (
      !["http:", "https:"].includes(url.protocol) ||
      !url.hostname || url.username || url.password ||
      url.pathname !== "/" || url.search || url.hash
    ) throw new Error();
    return url.origin;
  } catch {
    throw new Error("Invalid API_ORIGIN. Use an HTTP(S) origin without credentials, path, query, or fragment.");
  }
}
