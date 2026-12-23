"use client";

export default function ErrorPage() {
  return (
    <main className="account">
      <p className="brand">Store Builder</p>
      <h1>Something is not working</h1>
      <p>We could not load this page. Nothing you saved is lost.</p>
      <button type="button" onClick={() => window.location.reload()}>
        Try again
      </button>
    </main>
  );
}
