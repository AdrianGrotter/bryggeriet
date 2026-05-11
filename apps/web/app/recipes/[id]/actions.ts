"use server";

import { redirect } from "next/navigation";

import { serverFetch } from "@/lib/api";

export async function deleteRecipeAction(id: number): Promise<void> {
  // Best-effort delete. If the backend returns 404 (someone else already
  // deleted it, or the cookie is stale) we still send the user back to the
  // list — there's nothing useful to do on this page anyway.
  try {
    await serverFetch(`/api/recipes/${id}`, { method: "DELETE" });
  } catch {
    // Network error — still navigate back; the user can retry from the list.
  }
  redirect("/recipes");
}
