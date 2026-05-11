/**
 * Landing — authenticated home, greeting + entry tiles to Recipes/Brews + a small
 * API-health pill.
 *
 * Users: any authenticated user.
 * Data: getCurrentUser() (own profile) + /api/healthz (status pill).
 * Constraints: the API health pill is the developer's only at-a-glance signal
 * that the api project is wired correctly — don't drop it.
 *
 * See `docs/design/ui-conventions.md` for the cross-cutting rules.
 */
import Link from "next/link";

import { logoutAction } from "@/app/actions";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { getCurrentUser } from "@/lib/auth";

type HealthResult = { ok: true } | { ok: false; error: string };

async function fetchHealth(): Promise<HealthResult> {
  const base = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
  const url = `${base.replace(/\/$/, "")}/api/healthz`;
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) {
      return { ok: false, error: `HTTP ${res.status} ${res.statusText}` };
    }
    return { ok: true };
  } catch (err) {
    return {
      ok: false,
      error: err instanceof Error ? err.message : String(err),
    };
  }
}

export default async function Page() {
  const [user, health] = await Promise.all([getCurrentUser(), fetchHealth()]);

  // Defensive — middleware should send unauthenticated requests to /login
  // before we get here. If something slipped through (e.g. stale cookie that
  // the backend rejected), render a graceful fallback rather than a crash.
  if (!user) {
    return (
      <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center gap-6 p-6 text-center">
        <h1 className="text-3xl font-bold tracking-tight">
          Bryggeriet &mdash; The Brewery
        </h1>
        <p className="text-slate-600">
          Your session looks expired. Please sign in again.
        </p>
        <Button asChild>
          <Link href="/login">Go to sign in</Link>
        </Button>
      </main>
    );
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col gap-8 p-6">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            Hi, {user.name}!
          </h1>
          <p className="mt-1 text-slate-600">Welcome back to Bryggeriet.</p>
        </div>
        <form action={logoutAction}>
          <Button type="submit" variant="outline">
            Sign out
          </Button>
        </form>
      </header>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Link
          href="/recipes"
          className="group block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-950"
        >
          <Card className="transition-colors group-hover:bg-slate-50">
            <CardHeader>
              <CardTitle className="text-base">Recipes</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-slate-600">
                Browse, create, and edit your homebrew recipes.
              </p>
            </CardContent>
          </Card>
        </Link>

        <Link
          href="/brews"
          className="group block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-950"
        >
          <Card className="transition-colors group-hover:bg-slate-50">
            <CardHeader>
              <CardTitle className="text-base">Brews</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-slate-600">
                Track batches through brewing, fermenting, and conditioning.
              </p>
            </CardContent>
          </Card>
        </Link>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <CardTitle className="text-base">API health</CardTitle>
          <span
            className={cn(
              "rounded-full px-2 py-0.5 text-xs font-medium",
              health.ok
                ? "bg-emerald-100 text-emerald-800"
                : "bg-rose-100 text-rose-800",
            )}
          >
            {health.ok ? "up" : "down"}
          </span>
        </CardHeader>
        {!health.ok ? (
          <CardContent>
            <p className="text-sm text-rose-700">{health.error}</p>
          </CardContent>
        ) : null}
      </Card>
    </main>
  );
}
