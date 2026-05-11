/**
 * New recipe — render the shared RecipeForm in create mode.
 *
 * Users: any authenticated user (the new recipe is owned by current user).
 * Data: no fetches; the form is empty.
 * Constraints: form serializes nested arrays (grains/hops/etc.) via a hidden
 * JSON input — see §2. Don't flatten to per-field names.
 *
 * See `docs/design/ui-conventions.md` for the cross-cutting rules.
 */
import Link from "next/link";

import { Button } from "@/components/ui/button";

import { RecipeForm } from "../recipe-form";
import { createRecipeAction } from "./actions";

export const metadata = {
  title: "New recipe · Bryggeriet",
};

export default function NewRecipePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">New recipe</h1>
          <p className="mt-1 text-slate-600">
            Define a recipe and fill in the bits you know &mdash; everything
            except the name is optional.
          </p>
        </div>
        <Button asChild variant="outline">
          <Link href="/recipes">Back to recipes</Link>
        </Button>
      </header>
      <RecipeForm mode="create" action={createRecipeAction} />
    </main>
  );
}
