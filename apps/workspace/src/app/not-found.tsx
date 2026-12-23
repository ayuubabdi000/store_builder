import Link from "next/link";

export default function NotFoundPage() {
  return (
    <main className="account">
      <p className="brand">Store Builder</p>
      <h1>We could not find that page</h1>
      <p>
        <Link href="/workspaces">Go to your stores</Link>
      </p>
    </main>
  );
}
