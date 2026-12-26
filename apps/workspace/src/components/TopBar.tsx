import Link from "next/link";
import { Logo } from "@/components/Logo";
import { SignOutButton } from "@/components/SignOutButton";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import type { User } from "@/lib/api";

export function TopBar({ user }: { user: User | null }) {
  return (
    <header className="bar">
      <Link href={user ? "/workspaces" : "/"} className="home-link">
        <Logo />
      </Link>
      <div className="who">
        <ThemeSwitch />
        <nav aria-label="Account" className="who">
          {user ? (
            <>
              <span className="email">{user.email}</span>
              <SignOutButton />
            </>
          ) : (
            <>
              <Link href="/sign-in" className="pill light">Sign in</Link>
              <Link href="/register" className="pill">Get started</Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
