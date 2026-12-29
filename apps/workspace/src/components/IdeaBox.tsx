"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { Icon } from "@/components/Icon";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Brief, type Workspace } from "@/lib/api";
import { ideaBeforeSignIn, unsavedBrief } from "@/lib/unsaved";

/** One input for a store idea, like in a chat. Visitors sign up first, and their idea waits for them. */
export function IdeaBox({ signedIn }: { signedIn: boolean }) {
  const router = useRouter();
  const [idea, setIdea] = useState("");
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

    setError(null);
    setBusy(true);
    const created = await callApi<Workspace>("POST", "/workspaces", {});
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

  /** Enter sends, as in a chat. On a phone it makes a new line, because there is no Shift key to hold. */
  function onKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    if (!matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    event.preventDefault();
    if (idea.trim() && !busy) event.currentTarget.form?.requestSubmit();
  }

  return (
    <form className="chat" onSubmit={submit} noValidate>
      {error && <Notice error={error} />}
      <div className="chat-box">
        <label htmlFor="idea" className="hidden-label">
          Describe your store idea
        </label>
        <textarea
          id="idea"
          rows={1}
          maxLength={2000}
          value={idea}
          placeholder="A shop for hand-poured candles made from local beeswax…"
          onChange={(event) => setIdea(event.target.value)}
          onKeyDown={onKey}
        />
        <button type="submit" disabled={busy} title={signedIn ? "Create store" : "Start building"}>
          <Icon name="send" />
          <span className="hidden-label">{signedIn ? (busy ? "Creating…" : "Create store") : "Start building"}</span>
        </button>
      </div>
      {!signedIn && <p>Create an account to continue</p>}
    </form>
  );
}
