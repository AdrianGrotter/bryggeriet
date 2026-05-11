"use server";

import { redirect } from "next/navigation";

import { serverFetch } from "@/lib/api";
import type { RecipeWrite } from "@/lib/recipes";

export type RecipeFormState = { error: string } | null;

function parsePayload(formData: FormData): RecipeWrite | null {
  const raw = formData.get("payload");
  if (typeof raw !== "string" || raw === "") return null;
  try {
    return JSON.parse(raw) as RecipeWrite;
  } catch {
    return null;
  }
}

export async function updateRecipeAction(
  id: number,
  _prevState: RecipeFormState,
  formData: FormData,
): Promise<RecipeFormState> {
  const payload = parsePayload(formData);
  if (!payload) {
    return { error: "Form payload was missing or malformed." };
  }
  if (!payload.name || payload.name.trim() === "") {
    return { error: "Recipe name is required." };
  }

  let res: Response;
  try {
    res = await serverFetch(`/api/recipes/${id}`, {
      method: "PUT",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    return { error: "Could not reach the server. Please try again." };
  }

  if (res.status === 404) {
    return { error: "Recipe not found." };
  }
  if (res.status === 401) {
    return { error: "Your session has expired. Please sign in again." };
  }
  if (res.status === 403) {
    return { error: "You can only edit your own recipes." };
  }
  if (res.status === 422) {
    return { error: "Some fields are invalid. Please review your input." };
  }
  if (!res.ok) {
    return { error: `Unexpected error (${res.status}). Please try again.` };
  }

  redirect(`/recipes/${id}`);
}
