"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Composer } from "@/components/Composer";
import { Notice } from "@/components/Notice";
import { usePrice } from "@/components/Prices";
import { callApi, type ApiError, type Job } from "@/lib/api";

const KIND = "edit_store";

/** One line to say what should look different. The work and its result are on the page "Change the look". */
export function ChangeBox({ path, name }: { path: string; name: string }) {
  const router = useRouter();
  const price = usePrice();
  const [request, setRequest] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function send() {
    const wish = request.trim();
    if (!wish) return document.getElementById("wish")?.focus();
    setBusy(true);
    setError(null);
    const asked = await callApi<Job>("POST", `${path}/jobs`, { kind: KIND, request: wish }, price(KIND));
    if (asked.ok) return router.push(`${path}/edit`);
    setBusy(false);
    setError(asked.error);
  }

  return (
    <Composer
      id="wish"
      label="What should look different in your store?"
      placeholder={`Change the look of ${name}`}
      hint="For example: larger pictures on the first page. You see the result first."
      button="Make this change"
      kind={KIND}
      max={300}
      value={request}
      change={setRequest}
      send={() => void send()}
      busy={busy}
    >
      {error && <Notice error={error} />}
    </Composer>
  );
}
