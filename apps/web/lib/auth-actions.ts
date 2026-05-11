"use server";

import { cookies } from "next/headers";

/**
 * When a Server Action calls fetch() against the FastAPI backend and the
 * backend responds with a Set-Cookie header (login, register, logout-clear),
 * Next.js does NOT automatically forward that cookie to the browser. We have
 * to parse it from the upstream response and re-emit it via cookies().set().
 *
 * This function handles the single `bryggeriet_session` cookie that the
 * backend sets on login/register and clears on logout (with Max-Age=0).
 */
export async function forwardSetCookie(upstream: Response): Promise<void> {
  const setCookie = upstream.headers.get("set-cookie");
  if (!setCookie) return;

  // For our single cookie the header is straightforward: name=value; attr; attr; ...
  // Note: this is intentionally not a general-purpose Set-Cookie parser. A
  // header carrying multiple cookies (comma-joined by undici) would need
  // splitting; we control the backend and it only ever emits one cookie here.
  const [pair, ...rest] = setCookie.split(";").map((s) => s.trim());
  const eqIdx = pair.indexOf("=");
  if (eqIdx === -1) return;
  const name = pair.slice(0, eqIdx);
  const value = pair.slice(eqIdx + 1);

  const attrs: Record<string, string> = {};
  for (const a of rest) {
    if (a.includes("=")) {
      const [k, v] = a.split("=", 2);
      attrs[k.toLowerCase()] = v;
    } else {
      attrs[a.toLowerCase()] = "true";
    }
  }

  const sameSiteRaw = attrs.samesite?.toLowerCase();
  const sameSite: "lax" | "strict" | "none" =
    sameSiteRaw === "strict" || sameSiteRaw === "none" ? sameSiteRaw : "lax";

  const cookieStore = await cookies();
  cookieStore.set(name, value, {
    httpOnly: "httponly" in attrs,
    secure: "secure" in attrs,
    sameSite,
    path: attrs.path ?? "/",
    maxAge: attrs["max-age"] !== undefined ? Number(attrs["max-age"]) : undefined,
  });
}
