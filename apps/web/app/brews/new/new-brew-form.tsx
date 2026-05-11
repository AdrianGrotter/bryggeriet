"use client";

import Link from "next/link";
import { useActionState, useMemo, useState } from "react";
import { useFormStatus } from "react-dom";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { RecipeSummary } from "@/lib/recipes";

import { createBrewAction, type NewBrewFormState } from "./actions";

function todayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function defaultBrewName(recipe: RecipeSummary | undefined): string {
  if (!recipe) return "";
  return `${recipe.name} — ${todayIso()}`;
}

function SubmitButton() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" disabled={pending}>
      {pending ? "Creating..." : "Create brew"}
    </Button>
  );
}

type Props = {
  recipes: RecipeSummary[];
};

export function NewBrewForm({ recipes }: Props) {
  const [state, formAction] = useActionState<NewBrewFormState, FormData>(
    createBrewAction,
    null,
  );

  const [recipeId, setRecipeId] = useState<string>(
    recipes[0]?.id != null ? String(recipes[0].id) : "",
  );
  const selectedRecipe = useMemo(
    () => recipes.find((r) => String(r.id) === recipeId),
    [recipes, recipeId],
  );
  const [name, setName] = useState<string>(defaultBrewName(selectedRecipe));
  const [nameTouched, setNameTouched] = useState(false);

  // When the user changes the recipe, re-prefill the name unless they've
  // typed their own override.
  function onRecipeChange(next: string) {
    setRecipeId(next);
    if (!nameTouched) {
      const r = recipes.find((rr) => String(rr.id) === next);
      setName(defaultBrewName(r));
    }
  }

  return (
    <form action={formAction} className="space-y-6">
      <input type="hidden" name="status" value="planned" readOnly />

      <Card>
        <CardHeader>
          <CardTitle>Start a brew</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="recipe_id">Recipe</Label>
            <select
              id="recipe_id"
              name="recipe_id"
              value={recipeId}
              onChange={(e) => onRecipeChange(e.target.value)}
              required
              className="flex h-9 w-full rounded-md border border-slate-200 bg-transparent px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-slate-950"
            >
              {recipes.map((r) => {
                const abv = r.target_abv ? ` (${r.target_abv}%)` : "";
                return (
                  <option key={r.id} value={r.id}>
                    {r.name}
                    {abv}
                  </option>
                );
              })}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="name">Brew name</Label>
            <Input
              id="name"
              name="name"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                setNameTouched(true);
              }}
              required
              maxLength={200}
            />
            <p className="text-xs text-slate-500">
              Defaults to recipe name + today&apos;s date.
            </p>
          </div>
        </CardContent>
      </Card>

      {state?.error ? (
        <p
          role="alert"
          className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800"
        >
          {state.error}
        </p>
      ) : null}

      <div className="flex items-center justify-end gap-2">
        <Button type="button" variant="outline" asChild>
          <Link href="/brews">Cancel</Link>
        </Button>
        <SubmitButton />
      </div>
    </form>
  );
}
