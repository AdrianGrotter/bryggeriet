/**
 * Login — email + password Server Action that posts to /api/auth/login, parses
 * the upstream Set-Cookie, re-emits it via forwardSetCookie(), and redirects on
 * success.
 *
 * Users: unauthenticated (the proxy bounces anyone without a session here).
 * Data: form fields only (email, password). No server fetches at render time.
 * Constraints: stays a Server Action posting server-side — NOT client-side
 * fetch — otherwise the cookie round-trip breaks (§7).
 *
 * See `docs/design/ui-conventions.md` for the cross-cutting rules.
 */
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

import { LoginForm } from "./login-form";

export const metadata = {
  title: "Sign in · Bryggeriet",
};

export default function LoginPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-2xl">Sign in</CardTitle>
        <CardDescription>Welcome back to Bryggeriet.</CardDescription>
      </CardHeader>
      <CardContent>
        <LoginForm />
      </CardContent>
    </Card>
  );
}
