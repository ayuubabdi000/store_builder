"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Notice } from "@/components/Notice";
import { PasswordForm } from "@/components/PasswordForm";
import { callApi, saveFile, type ApiError } from "@/lib/api";
import { date } from "@/lib/texts";

/** Taking one's data along, and leaving. */
export function AccountWork({ deleteAt }: { deleteAt: string | null }) {
  const router = useRouter();
  const [open, setOpen] = useState<"download" | "delete" | null>(null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function keep() {
    setBusy(true);
    const result = await callApi("DELETE", "/account/deletion");
    setBusy(false);
    if (!result.ok) return setError(result.error);
    setOpen(null);
    router.refresh();
  }

  return (
    <>
      {deleteAt && (
        <section className="card" aria-labelledby="deleting">
          <h2 id="deleting">Your account will be deleted on {date(deleteAt)}</h2>
          {error && <Notice error={error} />}
          <p>
            Your stores are offline. Until then you can change your mind. The stores stay offline until you put
            them back.
          </p>
          <div className="actions">
            <button type="button" disabled={busy} onClick={keep}>Keep my account</button>
          </div>
        </section>
      )}

      <section className="card" aria-labelledby="data">
        <h2 id="data">Download your data</h2>
        <p>
          One file with your briefs, brands, products, pictures, and orders. Unpack it and open{" "}
          <strong>index.html</strong>. You do not need Store Builder for that.
        </p>
        {saved && <p className="success" role="status">Your file is ready. Look into your downloads.</p>}
        {open === "download" ? (
          <PasswordForm
            button="Download"
            busyText="Collecting everything…"
            cancel={() => setOpen(null)}
            send={async (password) => {
              setSaved(false);
              const problem = await saveFile("/account/download", { password }, "store-builder-data.zip");
              if (problem) return problem;
              setSaved(true);
              setOpen(null);
              return null;
            }}
          />
        ) : (
          <div className="actions">
            <button type="button" className="quiet" onClick={() => setOpen("download")}>Download my data…</button>
          </div>
        )}
      </section>

      {!deleteAt && (
        <section className="card" aria-labelledby="delete">
          <h2 id="delete">Delete your account</h2>
          <p>
            All your stores go offline at once. After 14 days your account and everything in it are deleted for
            good. Download your data first, if you want to keep it.
          </p>
          {open === "delete" ? (
            <PasswordForm
              button="Delete my account"
              busyText="One moment…"
              cancel={() => setOpen(null)}
              send={async (password) => {
                const result = await callApi("POST", "/account/deletion", { password });
                if (!result.ok) return result.error;
                router.refresh();
                return null;
              }}
            />
          ) : (
            <div className="actions">
              <button type="button" className="quiet" onClick={() => setOpen("delete")}>Delete my account…</button>
            </div>
          )}
        </section>
      )}
    </>
  );
}
