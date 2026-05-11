"use server";

import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";

import { serverFetch } from "@/lib/api";
import {
  BREW_EVENT_KINDS,
  type BrewEventCreate,
  type BrewEventKind,
  type BrewEventPatch,
  type BrewPatch,
  type BrewStatus,
} from "@/lib/brews";

export type ActualsFormState = { error: string } | null;
export type EventFormState = { error: string } | null;

function trimmedOrNull(v: FormDataEntryValue | null): string | null {
  if (typeof v !== "string") return null;
  const t = v.trim();
  return t === "" ? null : t;
}

function isBrewEventKind(v: unknown): v is BrewEventKind {
  return typeof v === "string" && (BREW_EVENT_KINDS as string[]).includes(v);
}

/**
 * Convert a `<input type="datetime-local">` value (no timezone) into an ISO
 * string the API expects. Local time is treated as the browser's locale and
 * serialized with offset.
 */
function datetimeLocalToIso(raw: string | null): string | null {
  if (!raw) return null;
  const d = new Date(raw);
  if (Number.isNaN(d.getTime())) return null;
  return d.toISOString();
}

function parsePayloadJson(
  raw: FormDataEntryValue | null,
): Record<string, unknown> | null | "invalid" {
  if (typeof raw !== "string" || raw.trim() === "") return null;
  try {
    const parsed = JSON.parse(raw) as unknown;
    if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
      return "invalid";
    }
    return parsed as Record<string, unknown>;
  } catch {
    return "invalid";
  }
}

// ---------------------------------------------------------------------------
// Brew-level mutations
// ---------------------------------------------------------------------------

/**
 * Status transition. `brewId` and `status` are pre-bound at the call site
 * (`transitionBrewStatusAction.bind(null, brewId, status)`) so each transition
 * button submits a unique action with no client-side state.
 */
export async function transitionBrewStatusAction(
  brewId: number,
  status: BrewStatus,
): Promise<void> {
  const patch: BrewPatch = { status };
  // The API sets brewed_at on entry to "brewing" and completed_at on entry
  // to "completed" / "abandoned"; the UI just sends the status change.
  const res = await serverFetch(`/api/brews/${brewId}`, {
    method: "PATCH",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (res.status === 403) {
    // Non-owner — the buttons are hidden in the UI; if we somehow get here,
    // surface a clear message via an error boundary.
    throw new Error("You can only update your own brews.");
  }
  if (!res.ok && res.status !== 400) {
    // 400 (invalid transition) shouldn't happen because we only render
    // valid buttons — but if it does, surface generically by reloading.
  }
  revalidatePath(`/brews/${brewId}`);
  revalidatePath("/brews");
}

export async function updateBrewActualsAction(
  brewId: number,
  _prevState: ActualsFormState,
  formData: FormData,
): Promise<ActualsFormState> {
  const patch: BrewPatch = {
    actual_og: trimmedOrNull(formData.get("actual_og")),
    actual_fg: trimmedOrNull(formData.get("actual_fg")),
    actual_abv: trimmedOrNull(formData.get("actual_abv")),
    actual_ibu: trimmedOrNull(formData.get("actual_ibu")),
    actual_ebc: trimmedOrNull(formData.get("actual_ebc")),
    actual_volume_l: trimmedOrNull(formData.get("actual_volume_l")),
    notes: trimmedOrNull(formData.get("notes")),
  };

  let res: Response;
  try {
    res = await serverFetch(`/api/brews/${brewId}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(patch),
    });
  } catch {
    return { error: "Could not reach the server. Please try again." };
  }

  if (res.status === 404) {
    return { error: "Brew not found." };
  }
  if (res.status === 401) {
    return { error: "Your session has expired. Please sign in again." };
  }
  if (res.status === 403) {
    return { error: "You can only edit your own brews." };
  }
  if (res.status === 422) {
    return { error: "Some fields are invalid. Please review your input." };
  }
  if (!res.ok) {
    return { error: `Unexpected error (${res.status}). Please try again.` };
  }

  revalidatePath(`/brews/${brewId}`);
  return null;
}

export async function deleteBrewAction(brewId: number): Promise<void> {
  try {
    const res = await serverFetch(`/api/brews/${brewId}`, { method: "DELETE" });
    if (res.status === 403) {
      throw new Error("You can only delete your own brews.");
    }
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("You can only")) {
      throw err;
    }
    // Best-effort delete; still navigate back.
  }
  revalidatePath("/brews");
  redirect("/brews");
}

// ---------------------------------------------------------------------------
// Event-level mutations
// ---------------------------------------------------------------------------

export async function addEventAction(
  brewId: number,
  _prevState: EventFormState,
  formData: FormData,
): Promise<EventFormState> {
  const rawKind = formData.get("kind");
  if (!isBrewEventKind(rawKind)) {
    return { error: "Pick a valid event kind." };
  }

  const payloadParsed = parsePayloadJson(formData.get("payload"));
  if (payloadParsed === "invalid") {
    return { error: "Payload must be a JSON object (or left empty)." };
  }

  const occurredAt = datetimeLocalToIso(
    typeof formData.get("occurred_at") === "string"
      ? (formData.get("occurred_at") as string)
      : null,
  );

  const body: BrewEventCreate = {
    kind: rawKind,
    occurred_at: occurredAt,
    note: trimmedOrNull(formData.get("note")),
    payload: payloadParsed,
  };

  let res: Response;
  try {
    res = await serverFetch(`/api/brews/${brewId}/events`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    return { error: "Could not reach the server. Please try again." };
  }

  if (res.status === 404) {
    return { error: "Brew not found." };
  }
  if (res.status === 401) {
    return { error: "Your session has expired. Please sign in again." };
  }
  if (res.status === 403) {
    return { error: "You can only add events to your own brews." };
  }
  if (res.status === 422) {
    return { error: "Some fields are invalid. Please review your input." };
  }
  if (!res.ok) {
    return { error: `Unexpected error (${res.status}). Please try again.` };
  }

  revalidatePath(`/brews/${brewId}`);
  return null;
}

export async function updateEventAction(
  brewId: number,
  eventId: number,
  _prevState: EventFormState,
  formData: FormData,
): Promise<EventFormState> {
  const rawKind = formData.get("kind");
  const payloadParsed = parsePayloadJson(formData.get("payload"));
  if (payloadParsed === "invalid") {
    return { error: "Payload must be a JSON object (or left empty)." };
  }
  const occurredAt = datetimeLocalToIso(
    typeof formData.get("occurred_at") === "string"
      ? (formData.get("occurred_at") as string)
      : null,
  );

  const patch: BrewEventPatch = {
    ...(isBrewEventKind(rawKind) ? { kind: rawKind } : {}),
    ...(occurredAt ? { occurred_at: occurredAt } : {}),
    note: trimmedOrNull(formData.get("note")),
    payload: payloadParsed,
  };

  let res: Response;
  try {
    res = await serverFetch(`/api/brews/${brewId}/events/${eventId}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(patch),
    });
  } catch {
    return { error: "Could not reach the server. Please try again." };
  }

  if (res.status === 404) {
    return { error: "Event not found." };
  }
  if (res.status === 401) {
    return { error: "Your session has expired. Please sign in again." };
  }
  if (res.status === 403) {
    return { error: "You can only edit events on your own brews." };
  }
  if (res.status === 422) {
    return { error: "Some fields are invalid. Please review your input." };
  }
  if (!res.ok) {
    return { error: `Unexpected error (${res.status}). Please try again.` };
  }

  revalidatePath(`/brews/${brewId}`);
  return null;
}

export async function deleteEventAction(
  brewId: number,
  eventId: number,
): Promise<void> {
  try {
    const res = await serverFetch(`/api/brews/${brewId}/events/${eventId}`, {
      method: "DELETE",
    });
    if (res.status === 403) {
      throw new Error("You can only delete events on your own brews.");
    }
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("You can only")) {
      throw err;
    }
    // Best-effort.
  }
  revalidatePath(`/brews/${brewId}`);
}
