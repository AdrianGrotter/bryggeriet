/**
 * Server-side helpers for talking to the FastAPI backend.
 *
 * Client-side fetches should use relative URLs ("/api/..."); the Vercel
 * rewrite (prod) and the next.config.ts rewrite (dev) make those same-origin
 * and the session cookie travels automatically.
 *
 * Server-side fetches need an absolute URL, and must forward the incoming
 * request's cookies so the backend can identify the session.
 */

export function apiBaseUrl(): string {
  return process.env.API_INTERNAL_URL ?? "http://localhost:8000";
}

/**
 * Fetch against the FastAPI backend from a server context (Server Component,
 * Route Handler, Server Action, middleware). Forwards the incoming request's
 * cookies on every call. Use this for any backend call where the user's
 * session must be on the request.
 */
export async function serverFetch(
  path: string,
  init?: RequestInit,
): Promise<Response> {
  const { cookies } = await import("next/headers");
  const cookieStore = await cookies();
  const cookieHeader = cookieStore
    .getAll()
    .map((c) => `${c.name}=${c.value}`)
    .join("; ");

  const url = `${apiBaseUrl().replace(/\/$/, "")}${path}`;

  return fetch(url, {
    ...init,
    cache: "no-store",
    headers: {
      ...(init?.headers ?? {}),
      ...(cookieHeader ? { cookie: cookieHeader } : {}),
    },
  });
}
