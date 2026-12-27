"use client";

import { t } from "@/lib/text";

export default function ErrorPage() {
  return (
    <div className="wide section empty">
      <h1>{t.broken}</h1>
      <p>{t.brokenText}</p>
      <button type="button" className="button" onClick={() => window.location.reload()}>
        {t.again}
      </button>
    </div>
  );
}
