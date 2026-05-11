"use server";

import { redirect } from "next/navigation";

import { serverFetch } from "@/lib/api";
import { forwardSetCookie } from "@/lib/auth-actions";

export async function logoutAction(): Promise<void> {
  // POST /api/auth/logout — backend returns 204 with a Max-Age=0 Set-Cookie
  // to clear the session. We forward that clear-cookie onto the outgoing
  // Next response so the browser actually drops the cookie.
  let upstream: Response | null = null;
  try {
    upstream = await serverFetch("/api/auth/logout", { method: "POST" });
  } catch {
    // Even if the upstream call fails, we want to send the user to /login.
    // Middleware will catch the session cookie next request and re-redirect
    // if needed. Silently swallow.
  }

  if (upstream) {
    await forwardSetCookie(upstream);
  }
  redirect("/login");
}
