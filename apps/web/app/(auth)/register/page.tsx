/**
 * Register — name + email + password Server Action that creates the user, opens
 * a session, forwards the Set-Cookie, and redirects on success.
 *
 * Users: unauthenticated.
 * Data: form fields only. No server fetches at render time.
 * Constraints: same as login (§7) — Server Action server-side, no client fetch.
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

import { RegisterForm } from "./register-form";

export const metadata = {
  title: "Create account · Bryggeriet",
};

export default function RegisterPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-2xl">Create account</CardTitle>
        <CardDescription>Join Bryggeriet to track your brews.</CardDescription>
      </CardHeader>
      <CardContent>
        <RegisterForm />
      </CardContent>
    </Card>
  );
}
