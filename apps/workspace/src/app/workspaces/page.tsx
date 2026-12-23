import type { Metadata } from "next";
import { SignOutButton } from "@/components/SignOutButton";
import { requireUser } from "@/lib/session";

export const metadata: Metadata = { title: "Your stores" };

export default async function WorkspacesPage() {
  const user = await requireUser();
  return (
    <>
      <header className="bar">
        <span className="brand">Store Builder</span>
        <span className="who">
          <span className="email">{user.email}</span>
          <SignOutButton />
        </span>
      </header>
      <main className="page">
        <h1>Your stores</h1>
        <p>You have no stores yet. Creating one is the next feature to be built.</p>
      </main>
    </>
  );
}
