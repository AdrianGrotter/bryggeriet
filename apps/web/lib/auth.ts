import { serverFetch } from "./api";

export type AuthedUser = {
  id: number;
  name: string;
  email: string;
  created_at: string;
};

/**
 * Look up the current user via GET /api/auth/me, forwarding the incoming
 * session cookie. Returns null if there is no valid session.
 *
 * Use from Server Components and Server Actions. Middleware should NOT call
 * this — it would add an API round-trip to every request. Middleware only
 * checks the cookie's presence; this function validates it against the API.
 */
export async function getCurrentUser(): Promise<AuthedUser | null> {
  const res = await serverFetch("/api/auth/me");
  if (!res.ok) return null;
  return (await res.json()) as AuthedUser;
}
