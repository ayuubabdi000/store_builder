/** Reads from the API while a page is prepared on the server. */

import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { cache } from "react";
import type { OpenPrices, User } from "@/lib/api";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

async function request(path: string): Promise<Response> {
  const cookie = (await cookies()).toString();
  return fetch(`${apiUrl}/api/v1${path}`, { headers: { cookie }, cache: "no-store" });
}

export const findUser = cache(async (): Promise<User | null> => {
  const response = await request("/auth/me");
  if (response.status === 401) return null;
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  return (await response.json()) as User;
});

/** Every private page calls this first. */
export async function requireUser(): Promise<User> {
  return (await findUser()) ?? redirect("/sign-in");
}

/** For what a page can do without. Somebody else's store is still not found. */
export async function loadIfPossible<T>(path: string): Promise<T | null> {
  const response = await request(path).catch(() => null);
  if (response?.status === 404) notFound();
  return response?.ok ? ((await response.json()) as T) : null;
}

/** What everybody can read before paying, or null while nothing is sold. */
export const openPrices = cache(async (): Promise<OpenPrices | null> => {
  const response = await request("/prices").catch(() => null);
  return response?.ok ? ((await response.json()) as OpenPrices) : null;
});

/** A finished store that the operator shows to everybody, once one was chosen. */
export const openExample = cache(async (): Promise<OpenPrices["example"]> => {
  const response = await request("/example").catch(() => null);
  return response?.ok ? ((await response.json()) as OpenPrices["example"]) : null;
});

/** For pages that anyone can open. */
export async function read<T>(path: string): Promise<T> {
  const response = await request(path);
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  return (await response.json()) as T;
}

export async function load<T>(path: string): Promise<T> {
  const response = await request(path);
  if (response.status === 401) redirect("/sign-in");
  // For a helper, a page that is only for the owner does not exist.
  if (response.status === 404 || response.status === 403) notFound();
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  return (await response.json()) as T;
}
