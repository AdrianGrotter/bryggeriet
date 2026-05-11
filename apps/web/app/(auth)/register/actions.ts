"use server";

import { redirect } from "next/navigation";

import { apiBaseUrl } from "@/lib/api";
import { forwardSetCookie } from "@/lib/auth-actions";

export type RegisterState = { error: string } | null;

export async function registerAction(
  _prevState: RegisterState,
  formData: FormData,
): Promise<RegisterState> {
  const name = String(formData.get("name") ?? "").trim();
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");

  if (!name || !email || !password) {
    return { error: "Name, email, and password are required." };
  }
  if (password.length < 8) {
    return { error: "Password must be at least 8 characters." };
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${apiBaseUrl().replace(/\/$/, "")}/api/auth/register`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ name, email, password }),
      cache: "no-store",
    });
  } catch {
    return { error: "Could not reach the server. Please try again." };
  }

  if (upstream.status === 409 || upstream.status === 400) {
    return { error: "That email is already registered." };
  }
  if (upstream.status === 422) {
    return { error: "Please check the form and try again." };
  }
  if (!upstream.ok) {
    return { error: `Unexpected error (${upstream.status}). Please try again.` };
  }

  await forwardSetCookie(upstream);
  redirect("/");
}
