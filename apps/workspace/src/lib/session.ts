/** Finds the signed-in user while a page is prepared on the server. */

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";
import type { User } from "@/lib/api";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

export const findUser = cache(async (): Promise<User | null> => {
  const cookie = (await cookies()).toString();
  if (!cookie) return null;
  const response = await fetch(`${apiUrl}/api/v1/auth/me`, { headers: { cookie }, cache: "no-store" });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  return (await response.json()) as User;
});

/** Every private page calls this first. */
export async function requireUser(): Promise<User> {
  return (await findUser()) ?? redirect("/sign-in");
}
