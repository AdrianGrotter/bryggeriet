/**
 * Recipe detail — full view of one recipe, including all nested children
 * (grains/yeasts/hops/additionals/mashings/fermentations) as ordered tables
 * plus a notes block.
 *
 * Users: any authenticated user can view. Owner sees Edit/Delete buttons;
 * non-owners see an amber read-only banner and no mutation controls.
 * Data: getRecipe(id) → RecipeRead (404 if missing) + getCurrentUser() for
 * isOwner.
 * Constraints: hide-don't-disable for non-owner controls (§1); preserve unit
 * labels in table headers (§5); render dashes (—) for missing values, never
 * blanks or zeros.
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
import { getCurrentUser } from "@/lib/auth";
import { getRecipe, type RecipeRead } from "@/lib/recipes";

import { deleteRecipeAction } from "./actions";

export const metadata = {
  title: "Recipe · Bryggeriet",
};

function parseId(raw: string): number | null {
  const n = Number(raw);
  return Number.isFinite(n) && Number.isInteger(n) && n > 0 ? n : null;
}

function fmt(v: string | number | null | undefined, unit = ""): string {
  if (v === null || v === undefined || v === "") return "—";
  return `${v}${unit}`;
}

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

type PageProps = {
  // Next 16 makes route params async. Awaiting `params` is the supported
  // pattern — synchronous access is deprecated and will warn in dev.
  params: Promise<{ id: string }>;
};

export default async function RecipeDetailPage({ params }: PageProps) {
  const { id: rawId } = await params;
  const id = parseId(rawId);
  if (id === null) {
    notFound();
  }
  const [recipe, currentUser] = await Promise.all([
    getRecipe(id),
    getCurrentUser(),
  ]);
  const isOwner = currentUser?.id === recipe.owner_id;

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">{recipe.name}</h1>
          <p className="mt-1 text-sm text-slate-600">by {recipe.owner_name}</p>
          <p className="mt-1 text-slate-600">
            Updated {formatDateTime(recipe.updated_at)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button asChild variant="outline">
            <Link href="/recipes">Back</Link>
          </Button>
          {isOwner ? (
            <>
              <Button asChild>
                <Link href={`/recipes/${recipe.id}/edit`}>Edit</Link>
              </Button>
              <form action={deleteRecipeAction.bind(null, recipe.id)}>
                <Button type="submit" variant="destructive">
                  Delete
                </Button>
              </form>
            </>
          ) : null}
        </div>
      </header>

      {!isOwner ? (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Viewing {recipe.owner_name}&apos;s recipe &mdash; read-only.
        </div>
      ) : null}

      <TargetsCard recipe={recipe} />
      <CarbonationCard recipe={recipe} />

      <Section title="Grains">
        {recipe.grains.length === 0 ? (
          <Empty label="No grains" />
        ) : (
          <Table
            headers={["Name", "Amount (g)", "EBC"]}
            rows={recipe.grains.map((g) => [g.name, fmt(g.amount_g), fmt(g.ebc)])}
          />
        )}
      </Section>

      <Section title="Yeasts">
        {recipe.yeasts.length === 0 ? (
          <Empty label="No yeasts" />
        ) : (
          <Table
            headers={["Name", "Amount (g)"]}
            rows={recipe.yeasts.map((y) => [y.name, fmt(y.amount_g)])}
          />
        )}
      </Section>

      <Section title="Hops">
        {recipe.hops.length === 0 ? (
          <Empty label="No hops" />
        ) : (
          <Table
            headers={[
              "Name",
              "Amount (g)",
              "Alpha (%)",
              "Duration (min)",
              "Dry hop",
              "FWH",
            ]}
            rows={recipe.hops.map((h) => [
              h.name,
              fmt(h.amount_g),
              fmt(h.alpha_acid_pct),
              fmt(h.duration_min),
              h.is_dry_hop ? "Yes" : "No",
              h.is_fwh ? "Yes" : "No",
            ])}
          />
        )}
      </Section>

      <Section title="Additionals">
        {recipe.additionals.length === 0 ? (
          <Empty label="No additionals" />
        ) : (
          <Table
            headers={["Name", "Amount (g)", "Duration (min)"]}
            rows={recipe.additionals.map((a) => [
              a.name,
              fmt(a.amount_g),
              fmt(a.duration_min),
            ])}
          />
        )}
      </Section>

      <Section title="Mashings">
        {recipe.mashings.length === 0 ? (
          <Empty label="No mashing steps" />
        ) : (
          <Table
            headers={["Duration (min)", "Temperature (°C)"]}
            rows={recipe.mashings.map((m) => [
              fmt(m.duration_min),
              fmt(m.temperature_c),
            ])}
          />
        )}
      </Section>

      <Section title="Fermentations">
        {recipe.fermentations.length === 0 ? (
          <Empty label="No fermentation steps" />
        ) : (
          <Table
            headers={["Duration (days)", "Temperature (°C)"]}
            rows={recipe.fermentations.map((f) => [
              fmt(f.duration_days),
              fmt(f.temperature_c),
            ])}
          />
        )}
      </Section>

      <Card>
        <CardHeader>
          <CardTitle>Notes</CardTitle>
        </CardHeader>
        <CardContent>
          {recipe.notes ? (
            <p className="whitespace-pre-wrap text-sm text-slate-700">
              {recipe.notes}
            </p>
          ) : (
            <p className="text-sm text-slate-500">No notes.</p>
          )}
        </CardContent>
      </Card>
    </main>
  );
}

function TargetsCard({ recipe }: { recipe: RecipeRead }) {
  const items: { label: string; value: string }[] = [
    { label: "OG", value: fmt(recipe.target_og) },
    { label: "FG", value: fmt(recipe.target_fg) },
    { label: "ABV", value: fmt(recipe.target_abv, "%") },
    { label: "IBU", value: fmt(recipe.target_ibu) },
    { label: "EBC", value: fmt(recipe.target_ebc) },
    { label: "Volume", value: fmt(recipe.target_volume_l, " L") },
    { label: "Boil", value: fmt(recipe.boil_time_min, " min") },
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle>Targets</CardTitle>
        <CardDescription>Planned numbers for this recipe.</CardDescription>
      </CardHeader>
      <CardContent>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-7">
          {items.map((it) => (
            <div key={it.label}>
              <dt className="text-xs uppercase tracking-wide text-slate-500">
                {it.label}
              </dt>
              <dd className="text-sm text-slate-900">{it.value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

function CarbonationCard({ recipe }: { recipe: RecipeRead }) {
  const hasAny =
    recipe.carb_co2_volumes ||
    recipe.carb_time_days ||
    recipe.carb_pressure_bar ||
    recipe.carb_temperature_c ||
    recipe.priming_sugar_type ||
    recipe.priming_sugar_g;
  if (!hasAny) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Carbonation</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
          <Pair label="CO2 vol" value={fmt(recipe.carb_co2_volumes)} />
          <Pair label="Time" value={fmt(recipe.carb_time_days, " d")} />
          <Pair label="Pressure" value={fmt(recipe.carb_pressure_bar, " bar")} />
          <Pair label="Temp" value={fmt(recipe.carb_temperature_c, " °C")} />
          <Pair label="Priming type" value={fmt(recipe.priming_sugar_type)} />
          <Pair label="Priming (g)" value={fmt(recipe.priming_sugar_g)} />
        </dl>
      </CardContent>
    </Card>
  );
}

function Pair({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="text-sm text-slate-900">{value}</dd>
    </div>
  );
}

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

function Empty({ label }: { label: string }) {
  return <p className="text-sm text-slate-500">{label}.</p>;
}

function Table({
  headers,
  rows,
}: {
  headers: string[];
  rows: (string | number)[][];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
            {headers.map((h) => (
              <th key={h} className="py-2 pr-4 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-slate-100 last:border-0">
              {row.map((cell, j) => (
                <td key={j} className="py-2 pr-4 text-slate-700">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
