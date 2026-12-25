"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Icon } from "@/components/Icon";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Brief, type Workspace } from "@/lib/api";
import { ideaBeforeSignIn, unsavedBrief } from "@/lib/unsaved";

/** The large box for a store idea. Visitors sign up first, and their idea waits for them. */
export function IdeaBox({ signedIn }: { signedIn: boolean }) {
  const router = useRouter();
  const nameInput = useRef<HTMLInputElement>(null);
  const [idea, setIdea] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const waiting = ideaBeforeSignIn.read();
    if (waiting) setIdea((current) => current || waiting);
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const description = idea.trim();
    if (!signedIn) {
      ideaBeforeSignIn.write(description || null);
      return router.push("/register");
    }

    const name = nameInput.current?.value.trim() ?? "";
    setError(null);
    setProblem(name ? null : "Give your store a name.");
    if (!name) return nameInput.current?.focus();

    setBusy(true);
    const created = await callApi<Workspace>("POST", "/workspaces", { name });
    if (!created.ok) {
      setBusy(false);
      return setError(created.error);
    }
    const path = `/workspaces/${created.data.id}/brief`;
    if (description) {
      const saved = await callApi<Brief>("PUT", path, { description });
      if (!saved.ok) unsavedBrief.write(path, { description }); // the brief page tries again
    }
    ideaBeforeSignIn.write(null);
    router.push(path);
  }

  return (
    <form className="idea" onSubmit={submit} noValidate>
      {error && <Notice error={error} />}
      <label htmlFor="idea" className="hidden-label">
        Describe your store idea
      </label>
      <textarea
        id="idea"
        rows={2}
        maxLength={2000}
        value={idea}
        placeholder="A shop for hand-poured candles made from local beeswax…"
        onChange={(event) => setIdea(event.target.value)}
      />
      <div className="idea-bar">
        {signedIn ? (
          <>
            <label htmlFor="name" className="hidden-label">
              Store name
            </label>
            <input
              ref={nameInput}
              id="name"
              maxLength={80}
              autoComplete="off"
              placeholder="Store name"
              aria-invalid={Boolean(problem)}
              aria-describedby={problem ? "name-problem" : undefined}
            />
          </>
        ) : (
          <span className="hint">Create an account to continue</span>
        )}
        <button type="submit" disabled={busy}>
          {signedIn ? (busy ? "Creating…" : "Create store") : "Start building"} <Icon name="next" />
        </button>
      </div>
      {problem && <p id="name-problem" className="problem">{problem}</p>}
    </form>
  );
}
