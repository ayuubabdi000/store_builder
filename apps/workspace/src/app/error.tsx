"use client";

import { Logo } from "@/components/Logo";

export default function ErrorPage() {
  return (
    <main className="account alone">
      <Logo />
      <h1>Something is not working</h1>
      <p>We could not load this page. Nothing you saved is lost.</p>
      <button type="button" onClick={() => window.location.reload()}>
        Try again
      </button>
    </main>
  );
}
