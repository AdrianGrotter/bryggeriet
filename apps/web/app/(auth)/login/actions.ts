"use server";

import { redirect } from "next/navigation";

import { apiBaseUrl } from "@/lib/api";
import { forwardSetCookie } from "@/lib/auth-actions";

export type LoginState = { error: string } | null;

export async function loginAction(
  _prevState: LoginState,
  formData: FormData,
): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");

  if (!email || !password) {
    return { error: "Email and password are required." };
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${apiBaseUrl().replace(/\/$/, "")}/api/auth/login`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ email, password }),
      cache: "no-store",
    });
  } catch {
    return { error: "Could not reach the server. Please try again." };
  }

  if (upstream.status === 401) {
    return { error: "Invalid email or password." };
  }
  if (upstream.status === 422) {
    return { error: "Please enter a valid email and password." };
  }
  if (!upstream.ok) {
    return { error: `Unexpected error (${upstream.status}). Please try again.` };
  }

  await forwardSetCookie(upstream);
  redirect("/");
}
