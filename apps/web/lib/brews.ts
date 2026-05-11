import { notFound } from "next/navigation";

import { serverFetch } from "./api";

// All numerics from the API are JSON strings (Decimal serialized as string) to
// preserve precision. We keep them as `string | null` end-to-end and only
// convert at display time.

export type BrewStatus =
  | "planned"
  | "brewing"
  | "fermenting"
  | "conditioning"
  | "completed"
  | "abandoned";

export type BrewEventKind =
  | "note"
  | "gravity_reading"
  | "temperature_reading"
  | "dry_hop"
  | "racking"
  | "bottling"
  | "sampling"
  | "other";

export type BrewEventRead = {
  id: number;
  kind: BrewEventKind;
  occurred_at: string;
  note: string | null;
  payload: Record<string, unknown> | null;
  created_at: string;
};

export type BrewEventCreate = {
  kind: BrewEventKind;
  occurred_at?: string | null;
  note?: string | null;
  payload?: Record<string, unknown> | null;
};

export type BrewEventPatch = Partial<BrewEventCreate>;

export type BrewSummary = {
  id: number;
  name: string;
  owner_name: string;
  status: BrewStatus;
  recipe_id: number;
  recipe_name: string;
  brewed_at: string | null;
  completed_at: string | null;
  updated_at: string;
};

export type BrewRead = {
  id: number;
  owner_id: number;
  owner_name: string;
  recipe_id: number;
  name: string;
  status: BrewStatus;
  actual_og: string | null;
  actual_fg: string | null;
  actual_abv: string | null;
  actual_ibu: string | null;
  actual_ebc: string | null;
  actual_volume_l: string | null;
  notes: string | null;
  brewed_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  events: BrewEventRead[];
};

export type BrewCreate = {
  recipe_id: number;
  name: string;
  status?: BrewStatus;
};

export type BrewPatch = {
  name?: string;
  status?: BrewStatus;
  actual_og?: string | null;
  actual_fg?: string | null;
  actual_abv?: string | null;
  actual_ibu?: string | null;
  actual_ebc?: string | null;
  actual_volume_l?: string | null;
  notes?: string | null;
  brewed_at?: string | null;
  completed_at?: string | null;
};

// Allowed transitions from each lifecycle status. Mirror the FastAPI side.
export const BREW_STATUS_TRANSITIONS: Record<BrewStatus, BrewStatus[]> = {
  planned: ["brewing", "abandoned"],
  brewing: ["fermenting", "abandoned"],
  fermenting: ["conditioning", "completed", "abandoned"],
  conditioning: ["completed", "abandoned"],
  completed: [],
  abandoned: [],
};

export const BREW_STATUSES: BrewStatus[] = [
  "planned",
  "brewing",
  "fermenting",
  "conditioning",
  "completed",
  "abandoned",
];

export const BREW_EVENT_KINDS: BrewEventKind[] = [
  "note",
  "gravity_reading",
  "temperature_reading",
  "dry_hop",
  "racking",
  "bottling",
  "sampling",
  "other",
];

export function brewStatusLabel(status: BrewStatus): string {
  switch (status) {
    case "planned":
      return "Planned";
    case "brewing":
      return "Brewing";
    case "fermenting":
      return "Fermenting";
    case "conditioning":
      return "Conditioning";
    case "completed":
      return "Completed";
    case "abandoned":
      return "Abandoned";
  }
}

export function brewStatusBadgeClasses(status: BrewStatus): string {
  switch (status) {
    case "planned":
      return "bg-slate-100 text-slate-800";
    case "brewing":
      return "bg-amber-100 text-amber-800";
    case "fermenting":
      return "bg-blue-100 text-blue-800";
    case "conditioning":
      return "bg-indigo-100 text-indigo-800";
    case "completed":
      return "bg-emerald-100 text-emerald-800";
    case "abandoned":
      return "bg-rose-100 text-rose-800";
  }
}

export function brewEventKindLabel(kind: BrewEventKind): string {
  switch (kind) {
    case "note":
      return "Note";
    case "gravity_reading":
      return "Gravity reading";
    case "temperature_reading":
      return "Temperature reading";
    case "dry_hop":
      return "Dry hop";
    case "racking":
      return "Racking";
    case "bottling":
      return "Bottling";
    case "sampling":
      return "Sampling";
    case "other":
      return "Other";
  }
}

export function isActiveBrewStatus(status: BrewStatus): boolean {
  return (
    status === "planned" ||
    status === "brewing" ||
    status === "fermenting" ||
    status === "conditioning"
  );
}

export async function listBrews(): Promise<BrewSummary[]> {
  const res = await serverFetch("/api/brews");
  if (!res.ok) {
    throw new Error(`Failed to load brews (${res.status})`);
  }
  return (await res.json()) as BrewSummary[];
}

export async function getBrew(id: number): Promise<BrewRead> {
  const res = await serverFetch(`/api/brews/${id}`);
  if (res.status === 404) {
    notFound();
  }
  if (!res.ok) {
    throw new Error(`Failed to load brew (${res.status})`);
  }
  return (await res.json()) as BrewRead;
}
