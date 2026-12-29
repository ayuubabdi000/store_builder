/** Reads the operator's overview. For everybody else, its pages do not exist. */

import { cookies } from "next/headers";
import { notFound } from "next/navigation";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

export type OperatorAnswer<T> = { data: T } | { needs: "proof" | "reason" };

export async function askOperator<T>(path: string): Promise<OperatorAnswer<T>> {
  const response = await fetch(`${apiUrl}/api/v1/operator${path}`, {
    headers: { cookie: (await cookies()).toString() },
    cache: "no-store",
  });
  if (response.status === 404 || response.status === 401) notFound();
  if (response.status === 403) {
    const code = ((await response.json()) as { error?: { code?: string } }).error?.code;
    return { needs: code === "reason_needed" ? "reason" : "proof" };
  }
  if (!response.ok) throw new Error(`The API answered ${response.status}`);
  return { data: (await response.json()) as T };
}

export type OperatorAccount = {
  id: string;
  email: string;
  created_at: string;
  confirmed: boolean;
  stores: number;
  use: Record<"ai" | "searches" | "pictures", number>;
  blocked: string | null;
  delete_at: string | null;
};

export type OperatorAccountDetails = OperatorAccount & {
  limits: Record<string, number>;
  normal: Record<string, number>;
  plan: { name: string; paid_until: string; stopped: boolean } | null;
  credits: {
    left: number;
    runs: boolean;
    turn: number; // the newest change, so that the same gift is never given twice
    changes: { turn: number; at: string; what: string; amount: number; after: number; work: string | null; why: string | null }[];
  };
  second_step: string | null; // since when it is on
  store_list: {
    id: string;
    address: string | null;
    state: string;
    closed_for: string[];
    blocked: string | null;
    created_at: string;
  }[];
  work: { kind: string; status: string; created_at: string; finished_at: string | null; error_code: string | null }[];
};
