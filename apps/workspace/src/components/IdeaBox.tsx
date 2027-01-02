"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Icon } from "@/components/Icon";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Brief, type Workspace } from "@/lib/api";
import { enterSends } from "@/lib/enter";
import { ideaBeforeSignIn, unsavedBrief, wayBeforeSignIn } from "@/lib/unsaved";

// At least 20 characters each, because the brief asks for that.
const EXAMPLES = ["Handmade bags for women", "Phone cases and chargers", "Coffee and coffee pots"];

type Props = {
  signedIn: boolean;
  /** What went wrong with the other way to begin, and whether it is working. */
  problem: ApiError | null;
  waits: boolean;
  /** The other way to begin, inside of the same box. */
  children: ReactNode;
};

/** One input for a store idea, like in a chat. Visitors sign up first, and their idea waits for them. */
export function IdeaBox({ signedIn, problem, waits, children }: Props) {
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
    if (waits) return;
    const description = idea.trim();
    wayBeforeSignIn.write(null); // the newest choice counts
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

  return (
    <form className="chat" onSubmit={submit} noValidate>
      {(error ?? problem) && <Notice error={(error ?? problem)!} />}
      <div className="chat-box">
        <label htmlFor="idea" className="hidden-label">
          Describe your store idea
        </label>
        <textarea
          id="idea"
          rows={2}
          maxLength={2000}
          value={idea}
          placeholder="For example: modest dresses for women in Hargeisa"
          onChange={(event) => setIdea(event.target.value)}
          onKeyDown={(event) => enterSends(event, Boolean(idea.trim()) && !busy)}
        />
        <div className="chat-tools">
          {children}
          <button type="submit" className="send" disabled={busy || waits} title={signedIn ? "Create store" : "Start building"}>
            <Icon name="send" />
            <span className="hidden-label">{signedIn ? (busy ? "Creating…" : "Create store") : "Start building"}</span>
          </button>
        </div>
      </div>
      <p className="hint">{signedIn ? "You can add photos on the next page." : "You make an account next. Your words stay."}</p>
      {!idea && (
        <div className="examples" role="group" aria-label="Examples to begin with">
          {EXAMPLES.map((one) => (
            <button
              key={one}
              type="button"
              className="quiet"
              onClick={() => {
                setIdea(one);
                document.getElementById("idea")?.focus();
              }}
            >
              {one}
            </button>
          ))}
        </div>
      )}
    </form>
  );
}
