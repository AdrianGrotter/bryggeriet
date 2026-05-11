import { notFound } from "next/navigation";

import { serverFetch } from "./api";

// All numerics are returned by the API as JSON strings (Decimal serialized as
// string) to preserve precision. We keep them as `string | null` everywhere on
// the wire and only convert to JS numbers at display time, never on round-trip.

export type RecipeGrain = {
  id?: number;
  position?: number;
  name: string;
  amount_g: string;
  ebc?: string | null;
};

export type RecipeYeast = {
  id?: number;
  position?: number;
  name: string;
  amount_g: string;
};

export type RecipeHop = {
  id?: number;
  position?: number;
  name: string;
  amount_g: string;
  alpha_acid_pct?: string | null;
  duration_min: number;
  is_dry_hop: boolean;
  is_fwh: boolean;
};

export type RecipeAdditional = {
  id?: number;
  position?: number;
  name: string;
  amount_g: string;
  duration_min?: number | null;
};

export type RecipeMashing = {
  id?: number;
  position?: number;
  duration_min: number;
  temperature_c: string;
};

export type RecipeFermentation = {
  id?: number;
  position?: number;
  duration_days: number;
  temperature_c: string;
};

export type RecipeWrite = {
  name: string;
  target_og?: string | null;
  target_fg?: string | null;
  target_abv?: string | null;
  target_ibu?: string | null;
  target_ebc?: string | null;
  boil_time_min?: number | null;
  target_volume_l?: string | null;
  carb_co2_volumes?: string | null;
  carb_time_days?: number | null;
  carb_pressure_bar?: string | null;
  carb_temperature_c?: string | null;
  priming_sugar_type?: string | null;
  priming_sugar_g?: string | null;
  notes?: string | null;
  grains: RecipeGrain[];
  yeasts: RecipeYeast[];
  hops: RecipeHop[];
  additionals: RecipeAdditional[];
  mashings: RecipeMashing[];
  fermentations: RecipeFermentation[];
};

export type RecipeRead = RecipeWrite & {
  id: number;
  owner_id: number;
  owner_name: string;
  created_at: string;
  updated_at: string;
};

export type RecipeSummary = {
  id: number;
  name: string;
  owner_name: string;
  target_volume_l: string | null;
  target_abv: string | null;
  created_at: string;
  updated_at: string;
};

export async function listRecipes(): Promise<RecipeSummary[]> {
  const res = await serverFetch("/api/recipes");
  if (!res.ok) {
    throw new Error(`Failed to load recipes (${res.status})`);
  }
  return (await res.json()) as RecipeSummary[];
}

export async function getRecipe(id: number): Promise<RecipeRead> {
  const res = await serverFetch(`/api/recipes/${id}`);
  if (res.status === 404) {
    notFound();
  }
  if (!res.ok) {
    throw new Error(`Failed to load recipe (${res.status})`);
  }
  return (await res.json()) as RecipeRead;
}
