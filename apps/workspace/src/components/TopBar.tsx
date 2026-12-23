import Link from "next/link";
import { SignOutButton } from "@/components/SignOutButton";
import type { User } from "@/lib/api";

export function TopBar({ user }: { user: User }) {
  return (
    <header className="bar">
      <Link href="/workspaces" className="brand">
        Store Builder
      </Link>
      <span className="who">
        <span className="email">{user.email}</span>
        <SignOutButton />
      </span>
    </header>
  );
}
