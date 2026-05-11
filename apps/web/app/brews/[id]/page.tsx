/**
 * Brew detail — the central page of the app. Header with status badge,
 * Target↔Actual table, inline ActualsForm, status transition buttons, event
 * timeline with add/edit/delete, danger zone.
 *
 * Users: any authenticated user can view. Owner sees all interactive panels
 * (status buttons, actuals form, add-event form, delete). Non-owners see the
 * read-only banner and only the event timeline (also read-only).
 * Data: getBrew(id) → BrewRead (with events) + getRecipe(brew.recipe_id) for
 * the Target column + getCurrentUser() for isOwner.
 * Constraints:
 *   - Target↔Actual side-by-side comparison is the *point* of this page (§10)
 *     — don't drop the Target column.
 *   - Status buttons render exactly BREW_STATUS_TRANSITIONS[brew.status]
 *     (§3). Terminal states render nothing; don't synthesize a "reactivate"
 *     button.
 *   - Read-only banner + control-hiding for non-owners (§1).
 *   - Status badge colors from the helper (§8).
 *
 * See `docs/design/ui-conventions.md` for the cross-cutting rules.
 */
import Link from "next/link";
import { notFound } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { getCurrentUser } from "@/lib/auth";
import {
  BREW_STATUS_TRANSITIONS,
  brewStatusBadgeClasses,
  brewStatusLabel,
  getBrew,
  type BrewRead,
} from "@/lib/brews";
import { getRecipe, type RecipeRead } from "@/lib/recipes";

import { deleteBrewAction } from "./actions";
import { ActualsForm } from "./actuals-form";
import { AddEventForm } from "./add-event-form";
import { DeleteBrewButton } from "./delete-brew-button";
import { EventList } from "./event-list";
import { StatusButtons } from "./status-buttons";

export const metadata = {
  title: "Brew · Bryggeriet",
};

function parseId(raw: string): number | null {
  const n = Number(raw);
  return Number.isFinite(n) && Number.isInteger(n) && n > 0 ? n : null;
}

function fmt(v: string | null, unit = ""): string {
  if (v === null || v === undefined || v === "") return "—";
  return `${v}${unit}`;
}

function formatDateTime(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

type PageProps = {
  // Next 16: await params.
  params: Promise<{ id: string }>;
};

export default async function BrewDetailPage({ params }: PageProps) {
  const { id: rawId } = await params;
  const id = parseId(rawId);
  if (id === null) {
    notFound();
  }
  const [brew, currentUser] = await Promise.all([
    getBrew(id),
    getCurrentUser(),
  ]);
  // Need the recipe for the "targets" half of the targets-vs-actuals table.
  const recipe = await getRecipe(brew.recipe_id);
  const allowed = BREW_STATUS_TRANSITIONS[brew.status];
  const isOwner = currentUser?.id === brew.owner_id;

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-bold tracking-tight">{brew.name}</h1>
            <span
              className={cn(
                "rounded-full px-2 py-0.5 text-xs font-medium",
                brewStatusBadgeClasses(brew.status),
              )}
            >
              {brewStatusLabel(brew.status)}
            </span>
          </div>
          <p className="text-sm text-slate-600">by {brew.owner_name}</p>
          <p className="text-sm text-slate-600">
            From recipe{" "}
            <Link
              href={`/recipes/${brew.recipe_id}`}
              className="font-medium text-slate-800 underline-offset-4 hover:underline"
            >
              {recipe.name}
            </Link>
            {brew.brewed_at ? (
              <>
                {" · "}Brewed {formatDateTime(brew.brewed_at)}
              </>
            ) : null}
            {brew.completed_at ? (
              <>
                {" · "}Completed {formatDateTime(brew.completed_at)}
              </>
            ) : null}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button asChild variant="outline">
            <Link href="/brews">Back</Link>
          </Button>
        </div>
      </header>

      {!isOwner ? (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Viewing {brew.owner_name}&apos;s brew &mdash; read-only.
        </div>
      ) : null}

      {isOwner ? (
        <Card>
          <CardHeader>
            <CardTitle>Status</CardTitle>
            <CardDescription>
              Move the brew through its lifecycle. Buttons only appear for
              valid next-states from the current status.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <StatusButtons brewId={brew.id} current={brew.status} allowed={allowed} />
          </CardContent>
        </Card>
      ) : null}

      <TargetsVsActualsCard brew={brew} recipe={recipe} />

      {isOwner ? (
        <Card>
          <CardHeader>
            <CardTitle>Actuals &amp; notes</CardTitle>
            <CardDescription>
              Numbers you measured during this batch. Inline edit &mdash; saves
              via PATCH.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ActualsForm brew={brew} />
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Timeline</CardTitle>
          <CardDescription>
            {isOwner
              ? "Chronological events for this brew. Newest changes can be added below."
              : "Chronological events for this brew."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <EventList brewId={brew.id} events={brew.events} isOwner={isOwner} />
          {isOwner ? <AddEventForm brewId={brew.id} /> : null}
        </CardContent>
      </Card>

      {isOwner ? (
        <Card className="border-rose-200">
          <CardHeader>
            <CardTitle className="text-rose-700">Danger zone</CardTitle>
            <CardDescription>
              Deleting a brew also deletes its events. There&apos;s no undo.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <DeleteBrewButton action={deleteBrewAction.bind(null, brew.id)} />
          </CardContent>
        </Card>
      ) : null}
    </main>
  );
}

function TargetsVsActualsCard({
  brew,
  recipe,
}: {
  brew: BrewRead;
  recipe: RecipeRead;
}) {
  const rows: { label: string; target: string; actual: string }[] = [
    { label: "OG", target: fmt(recipe.target_og ?? null), actual: fmt(brew.actual_og) },
    { label: "FG", target: fmt(recipe.target_fg ?? null), actual: fmt(brew.actual_fg) },
    {
      label: "ABV",
      target: fmt(recipe.target_abv ?? null, "%"),
      actual: fmt(brew.actual_abv, "%"),
    },
    { label: "IBU", target: fmt(recipe.target_ibu ?? null), actual: fmt(brew.actual_ibu) },
    { label: "EBC", target: fmt(recipe.target_ebc ?? null), actual: fmt(brew.actual_ebc) },
    {
      label: "Volume",
      target: fmt(recipe.target_volume_l ?? null, " L"),
      actual: fmt(brew.actual_volume_l, " L"),
    },
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle>Targets vs Actuals</CardTitle>
        <CardDescription>
          Side-by-side comparison with the recipe.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
                <th className="py-2 pr-4 font-medium">Metric</th>
                <th className="py-2 pr-4 font-medium">Target</th>
                <th className="py-2 pr-4 font-medium">Actual</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr
                  key={r.label}
                  className="border-b border-slate-100 last:border-0"
                >
                  <td className="py-2 pr-4 font-medium text-slate-900">
                    {r.label}
                  </td>
                  <td className="py-2 pr-4 text-slate-700">{r.target}</td>
                  <td className="py-2 pr-4 text-slate-700">{r.actual}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}
