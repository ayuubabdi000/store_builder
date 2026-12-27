"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

type Found = { total: number; accounts: { id: string; email: string }[] };

/** Sent in the body, so that no address of a person ends up in the address of a page. */
export function FindAccount() {
  const [found, setFound] = useState<Found | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  async function find(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = String(new FormData(event.currentTarget).get("text")).trim();
    if (!text) return setFound(null);
    const result = await callApi<Found>("POST", "/operator/accounts/search", { text });
    setError(result.ok ? null : result.error);
    setFound(result.ok ? result.data : null);
  }

  return (
    <section className="card" aria-label="Find an account">
      <form className="confirm" method="post" onSubmit={find}>
        {error && <Notice error={error} />}
        <label htmlFor="find">Part of the email address</label>
        <input id="find" name="text" type="search" maxLength={100} autoComplete="off" />
        <div className="actions"><button type="submit" className="quiet">Find</button></div>
      </form>
      <div role="status">
        {found && (
          <>
            <p>{found.total === 1 ? "1 account found" : `${found.total} accounts found`}</p>
            <ul>{found.accounts.map((one) => <li key={one.id}><Link href={`/operator/accounts/${one.id}`} prefetch={false}>{one.email}</Link></li>)}</ul>
          </>
        )}
      </div>
    </section>
  );
}
