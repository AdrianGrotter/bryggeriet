"use server";

import { redirect } from "next/navigation";

import { serverFetch } from "@/lib/api";

export async function deleteRecipeAction(id: number): Promise<void> {
  // Best-effort delete. If the backend returns 404 (someone else already
  // deleted it, or the cookie is stale) we still send the user back to the
  // list — there's nothing useful to do on this page anyway.
  //
  // 403 (non-owner) shouldn't happen via the UI because the Delete button is
  // hidden for non-owners; if it does, we throw a friendly error so any
  // surfacing error boundary shows something sensible.
  try {
    const res = await serverFetch(`/api/recipes/${id}`, { method: "DELETE" });
    if (res.status === 403) {
      throw new Error("You can only delete your own recipes.");
    }
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("You can only")) {
      throw err;
    }
    // Network error — still navigate back; the user can retry from the list.
  }
  redirect("/recipes");
}
