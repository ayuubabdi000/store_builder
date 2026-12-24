"use client";

export default function ErrorPage() {
  return (
    <div className="wide section empty">
      <h1>The shop did not load</h1>
      <p>This is a problem on our side. Please try again in a moment.</p>
      <button type="button" className="button" onClick={() => window.location.reload()}>
        Try again
      </button>
    </div>
  );
}
