"use client";

import { ColoredSide } from "@/components/ColoredSide";

export default function ErrorPage() {
  return (
    <main className="split">
      <ColoredSide />
      <div className="account">
        <h1>Something is not working</h1>
        <p>We could not load this page. Nothing you saved is lost.</p>
        <button type="button" onClick={() => window.location.reload()}>
          Try again
        </button>
      </div>
    </main>
  );
}
