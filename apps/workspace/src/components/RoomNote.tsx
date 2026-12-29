"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type Plan } from "@/lib/api";
import { explain, fill, textsFor, type Language } from "@/lib/language";
import { roomNews } from "@/lib/room";

type Props = {
  plan: Plan;
  mail: boolean; // whether we can send messages at all
  language: Language;
  /** On the page "Publish": only what is in the way, with the way to the plans. */
  publishing?: boolean;
};

/** Whether there is room for this owner's store, before they pay, and the list of those who want to know. */
export function RoomNote({ plan, mail, language, publishing = false }: Props) {
  const router = useRouter();
  const all = textsFor(language);
  const t = all.plan.room;
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const news = roomNews(plan);
  if (news === null || (publishing && news === "free")) return null;
  if (news === "free") return <p className="hint">{t.free}</p>;

  async function change(method: "POST" | "DELETE") {
    setBusy(true);
    const result = await callApi<Plan>(method, "/account/plan/wait");
    setBusy(false);
    setError(result.ok ? null : explain(all, result.error));
    router.refresh();
  }

  return (
    <section className="card" aria-labelledby="room">
      <h2 id="room">{news === "first" ? t.firstTitle : t.title}</h2>
      <p>{fill(t[news], { months: String(plan.months_needed ?? "") })}</p>
      {error && <Notice error={error} />}
      {news !== "first" && (
        <>
          <p role="status">{plan.waits === "told" && <strong>{mail ? t.askedMail : t.asked}</strong>}</p>
          <div className="actions">
            {plan.waits === "told" ? (
              <button type="button" className="quiet" disabled={busy} onClick={() => change("DELETE")}>{t.stop}</button>
            ) : (
              <button type="button" className={news === "none" ? undefined : "quiet"} disabled={busy} onClick={() => change("POST")}>{t.ask}</button>
            )}
            {publishing && <Link className="pill light" href="/account/plan">{all.plan.open}</Link>}
          </div>
        </>
      )}
    </section>
  );
}
