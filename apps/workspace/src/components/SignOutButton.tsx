"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { callApi } from "@/lib/api";

export function SignOutButton() {
  const router = useRouter();
  const [state, setState] = useState<"ready" | "busy" | "failed">("ready");

  async function signOut() {
    setState("busy");
    const result = await callApi("POST", "/auth/sign-out");
    if (!result.ok) return setState("failed");
    router.replace("/sign-in");
    router.refresh();
  }

  return (
    <>
      {state === "failed" && <span role="alert">Sign-out failed. Try again.</span>}
      <button type="button" className="quiet" onClick={signOut} disabled={state === "busy"}>
        Sign out
      </button>
    </>
  );
}
