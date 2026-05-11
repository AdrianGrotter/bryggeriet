/**
 * Brews list — every authenticated user's brews, grouped into Active / Done /
 * Abandoned. Owner attribution on each card; status pill colored from the
 * BREW_STATUS_BADGE_COLORS map.
 *
 * Users: any authenticated user (cross-owner reads are open per §1).
 * Data: listBrews() → BrewSummary[].
 * Constraints: owner attribution (§1); status badge colors from the helper —
 * never invent new color mappings (§8); empty state has a primary CTA.
 *
 * See `docs/design/ui-conventions.md` for the cross-cutting rules.
 */
import Link from "next/link";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";
import {
  brewStatusBadgeClasses,
  brewStatusLabel,
  listBrews,
  type BrewStatus,
  type BrewSummary,
} from "@/lib/brews";

export const metadata = {
  title: "Brews · Bryggeriet",
};

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return iso;
  }
}

const ACTIVE: BrewStatus[] = ["planned", "brewing", "fermenting", "conditioning"];

export default async function BrewsPage() {
  const brews = await listBrews();
  const active = brews.filter((b) => ACTIVE.includes(b.status));
  const done = brews.filter((b) => b.status === "completed");
  const abandoned = brews.filter((b) => b.status === "abandoned");

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Brews</h1>
          <p className="mt-1 text-slate-600">
            Each brew is one batch tracked through its lifecycle.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button asChild variant="outline">
            <Link href="/">Home</Link>
          </Button>
          <Button asChild>
            <Link href="/brews/new">New brew</Link>
          </Button>
        </div>
      </header>

      {brews.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>No brews yet</CardTitle>
            <CardDescription>
              Start brewing &mdash; pick one of your recipes and log a batch.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild>
              <Link href="/brews/new">Start brewing</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <>
          <BrewSection title="Active" brews={active} emptyLabel="No active brews." />
          <BrewSection title="Done" brews={done} emptyLabel="No completed brews." />
          <BrewSection
            title="Abandoned"
            brews={abandoned}
            emptyLabel="No abandoned brews."
            dim
          />
        </>
      )}
    </main>
  );
}

function BrewSection({
  title,
  brews,
  emptyLabel,
  dim = false,
}: {
  title: string;
  brews: BrewSummary[];
  emptyLabel: string;
  dim?: boolean;
}) {
  return (
    <section className={cn("space-y-3", dim && "opacity-70")}>
      <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
      {brews.length === 0 ? (
        <p className="text-sm text-slate-500">{emptyLabel}</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {brews.map((b) => (
            <BrewCard key={b.id} brew={b} />
          ))}
        </div>
      )}
    </section>
  );
}

function BrewCard({ brew }: { brew: BrewSummary }) {
  return (
    <Card className="transition-colors hover:bg-slate-50">
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <Link
            href={`/brews/${brew.id}`}
            className="block focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-950"
          >
            <CardTitle className="text-lg hover:underline">
              {brew.name}
            </CardTitle>
          </Link>
          <span
            className={cn(
              "shrink-0 rounded-full px-2 py-0.5 text-xs font-medium",
              brewStatusBadgeClasses(brew.status),
            )}
          >
            {brewStatusLabel(brew.status)}
          </span>
        </div>
        <p className="text-xs text-slate-500">by {brew.owner_name}</p>
        <CardDescription>
          From recipe{" "}
          <Link
            href={`/recipes/${brew.recipe_id}`}
            className="text-slate-700 underline-offset-4 hover:underline"
          >
            {brew.recipe_name}
          </Link>
        </CardDescription>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-2 text-sm text-slate-700">
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-500">
            Brewed
          </div>
          <div>{formatDate(brew.brewed_at)}</div>
        </div>
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-500">
            Completed
          </div>
          <div>{formatDate(brew.completed_at)}</div>
        </div>
      </CardContent>
    </Card>
  );
}
