/**
 * Recipes list — every authenticated user's recipes, with "by {owner_name}"
 * attribution. Empty state has a CTA to create the first one.
 *
 * Users: any authenticated user (cross-owner reads are open per §1).
 * Data: listRecipes() → RecipeSummary[].
 * Constraints: owner attribution required (§1); empty state has a primary CTA.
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
import { listRecipes, type RecipeSummary } from "@/lib/recipes";

export const metadata = {
  title: "Recipes · Bryggeriet",
};

function formatVolume(v: string | null): string {
  if (!v) return "—";
  const n = Number(v);
  return Number.isFinite(n) ? `${n} L` : v;
}

function formatAbv(v: string | null): string {
  if (!v) return "—";
  const n = Number(v);
  return Number.isFinite(n) ? `${n}%` : v;
}

function formatDate(iso: string): string {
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

export default async function RecipesPage() {
  const recipes = await listRecipes();

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Recipes</h1>
          <p className="mt-1 text-slate-600">
            Your homebrew recipes &mdash; click one to see the details.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button asChild variant="outline">
            <Link href="/">Home</Link>
          </Button>
          <Button asChild>
            <Link href="/recipes/new">New recipe</Link>
          </Button>
        </div>
      </header>

      {recipes.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>No recipes yet</CardTitle>
            <CardDescription>
              Create your first one to start tracking.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild>
              <Link href="/recipes/new">Create a recipe</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {recipes.map((r) => (
            <RecipeCard key={r.id} recipe={r} />
          ))}
        </div>
      )}
    </main>
  );
}

function RecipeCard({ recipe }: { recipe: RecipeSummary }) {
  return (
    <Link
      href={`/recipes/${recipe.id}`}
      className="group block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-950"
    >
      <Card className="transition-colors group-hover:bg-slate-50">
        <CardHeader>
          <CardTitle className="text-lg">{recipe.name}</CardTitle>
          <p className="text-xs text-slate-500">by {recipe.owner_name}</p>
          <CardDescription>
            Updated {formatDate(recipe.updated_at)}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-2 text-sm text-slate-700">
          <div>
            <div className="text-xs uppercase tracking-wide text-slate-500">
              ABV
            </div>
            <div>{formatAbv(recipe.target_abv)}</div>
          </div>
          <div>
            <div className="text-xs uppercase tracking-wide text-slate-500">
              Volume
            </div>
            <div>{formatVolume(recipe.target_volume_l)}</div>
          </div>
        </CardContent>
      </Card>
    </Link>
  );
}
