/**
 * New brew — pick a recipe to instantiate from, set a brew name, status
 * defaults to 'planned'. Falls back to "Create a recipe first" when the user
 * has none.
 *
 * Users: any authenticated user (you can brew from any recipe, not just your
 * own — see §1).
 * Data: listRecipes() to populate the dropdown.
 * Constraints: name prefills to "<recipe name> — YYYY-MM-DD"; status is a
 * hidden field fixed at 'planned' (don't let users pick a starting status —
 * that's what the transition machine is for, §3).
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
import { listRecipes } from "@/lib/recipes";

import { NewBrewForm } from "./new-brew-form";

export const metadata = {
  title: "New brew · Bryggeriet",
};

export default async function NewBrewPage() {
  const recipes = await listRecipes();

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">New brew</h1>
          <p className="mt-1 text-slate-600">
            Pick a recipe and start a batch.
          </p>
        </div>
        <Button asChild variant="outline">
          <Link href="/brews">Back to brews</Link>
        </Button>
      </header>

      {recipes.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Create a recipe first</CardTitle>
            <CardDescription>
              You can&apos;t brew without a recipe. Add one and then come back.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild>
              <Link href="/recipes/new">New recipe</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <NewBrewForm recipes={recipes} />
      )}
    </main>
  );
}
