/**
 * Recipe edit — RecipeForm in edit mode, prefilled with the recipe's current
 * values. Non-owners are redirected to the detail page on entry.
 *
 * Users: owner only. Non-owners → redirect(/recipes/[id]) defense-in-depth.
 * Data: getRecipe(id) + getCurrentUser() for the ownership check.
 * Constraints: form serializes nested arrays via hidden JSON input (§2);
 * keep the redirect even though the API would 403 on PUT — better UX than
 * letting users fill the form first.
 *
 * See `docs/design/ui-conventions.md` for the cross-cutting rules.
 */
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { Button } from "@/components/ui/button";
import { getCurrentUser } from "@/lib/auth";
import { getRecipe } from "@/lib/recipes";

import { RecipeForm } from "../../recipe-form";
import { updateRecipeAction } from "./actions";

export const metadata = {
  title: "Edit recipe · Bryggeriet",
};

function parseId(raw: string): number | null {
  const n = Number(raw);
  return Number.isFinite(n) && Number.isInteger(n) && n > 0 ? n : null;
}

type PageProps = {
  // Next 16: `params` is a Promise that must be awaited.
  params: Promise<{ id: string }>;
};

export default async function EditRecipePage({ params }: PageProps) {
  const { id: rawId } = await params;
  const id = parseId(rawId);
  if (id === null) {
    notFound();
  }
  const [recipe, currentUser] = await Promise.all([
    getRecipe(id),
    getCurrentUser(),
  ]);
  if (currentUser?.id !== recipe.owner_id) {
    // Defense-in-depth: the backend will 403, but bounce non-owners out of the
    // form before they fill anything in.
    redirect(`/recipes/${id}`);
  }

  // Server actions can't easily close over arguments at definition time, so
  // we bind the id into the action here and pass the resulting action down
  // to the client form.
  const boundAction = updateRecipeAction.bind(null, id);

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-6">
      <header className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            Edit &mdash; {recipe.name}
          </h1>
          <p className="mt-1 text-slate-600">
            Update any field and save to write changes back to the API.
          </p>
        </div>
        <Button asChild variant="outline">
          <Link href={`/recipes/${recipe.id}`}>Cancel</Link>
        </Button>
      </header>
      <RecipeForm
        mode="edit"
        action={boundAction}
        recipeId={recipe.id}
        initial={recipe}
      />
    </main>
  );
}
