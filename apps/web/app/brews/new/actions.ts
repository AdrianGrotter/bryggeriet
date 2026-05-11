"use server";

import { redirect } from "next/navigation";

import { serverFetch } from "@/lib/api";
import type { BrewCreate, BrewRead, BrewStatus } from "@/lib/brews";

export type NewBrewFormState = { error: string } | null;

function parseRecipeId(formData: FormData): number | null {
  const raw = formData.get("recipe_id");
  if (typeof raw !== "string" || raw === "") return null;
  const n = Number(raw);
  return Number.isFinite(n) && Number.isInteger(n) && n > 0 ? n : null;
}

function parseStatus(formData: FormData): BrewStatus | undefined {
  const raw = formData.get("status");
  if (typeof raw !== "string" || raw === "") return undefined;
  const allowed: BrewStatus[] = [
    "planned",
    "brewing",
    "fermenting",
    "conditioning",
    "completed",
    "abandoned",
  ];
  return (allowed as string[]).includes(raw) ? (raw as BrewStatus) : undefined;
}

export async function createBrewAction(
  _prevState: NewBrewFormState,
  formData: FormData,
): Promise<NewBrewFormState> {
  const recipeId = parseRecipeId(formData);
  if (recipeId === null) {
    return { error: "Please pick a recipe to brew." };
  }
  const rawName = formData.get("name");
  const name = typeof rawName === "string" ? rawName.trim() : "";
  if (name === "") {
    return { error: "Brew name is required." };
  }

  const payload: BrewCreate = {
    recipe_id: recipeId,
    name,
    status: parseStatus(formData),
  };

  let res: Response;
  try {
    res = await serverFetch("/api/brews", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    return { error: "Could not reach the server. Please try again." };
  }

  if (res.status === 401) {
    return { error: "Your session has expired. Please sign in again." };
  }
  if (res.status === 400) {
    return { error: "That recipe is not available." };
  }
  if (res.status === 422) {
    return { error: "Some fields are invalid. Please review your input." };
  }
  if (!res.ok) {
    return { error: `Unexpected error (${res.status}). Please try again.` };
  }

  const created = (await res.json()) as BrewRead;
  redirect(`/brews/${created.id}`);
}
