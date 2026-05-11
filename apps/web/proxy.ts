import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = "bryggeriet_session";

/**
 * Cookie-presence gate for protected routes.
 *
 * We deliberately do NOT validate the session against the API here — that
 * would add a network round-trip to every request. Server Components and
 * Server Actions call getCurrentUser() to do the real validation; this
 * proxy just keeps logged-out users out of the app shell.
 *
 * Renamed from middleware.ts → proxy.ts to match Next 16's new file
 * convention. The behaviour is identical; only the file name and the
 * exported function name changed.
 */
export function proxy(request: NextRequest) {
  const sessionCookie = request.cookies.get(SESSION_COOKIE);
  if (sessionCookie?.value) {
    return NextResponse.next();
  }

  const { pathname, search } = request.nextUrl;
  const from = `${pathname}${search}`;
  const loginUrl = new URL("/login", request.url);
  if (from && from !== "/") {
    loginUrl.searchParams.set("from", from);
  }
  return NextResponse.redirect(loginUrl);
}

export const config = {
  // Exclude Next.js internals, the auth pages themselves, and /api/* (the
  // backend handles its own auth). Everything else gets the cookie check.
  matcher: ["/((?!_next/static|_next/image|favicon.ico|login|register|api).*)"],
};
