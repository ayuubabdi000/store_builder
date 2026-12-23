"use client";

import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Workspace } from "@/lib/api";

export function NewStoreForm() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = input.current?.value.trim() ?? "";
    setError(null);
    setProblem(name ? null : "Give your store a name.");
    if (!name) return input.current?.focus();

    setBusy(true);
    const result = await callApi<Workspace>("POST", "/workspaces", { name });
    if (result.ok) return router.push(`/workspaces/${result.data.id}/brief`);
    setBusy(false);
    setError(result.error);
  }

  return (
    <form className="panel" onSubmit={submit} noValidate>
      <h2>Create a store</h2>
      {error && <Notice error={error} />}
      <label htmlFor="name">Store name</label>
      <div className="row">
        <input
          ref={input}
          id="name"
          maxLength={80}
          autoComplete="off"
          aria-invalid={Boolean(problem)}
          aria-describedby={problem ? "name-problem" : "name-hint"}
        />
        <button type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create store"}
        </button>
      </div>
      {problem ? (
        <p id="name-problem" className="problem">{problem}</p>
      ) : (
        <p id="name-hint" className="hint">Only you see this name. The public one comes later.</p>
      )}
    </form>
  );
}
