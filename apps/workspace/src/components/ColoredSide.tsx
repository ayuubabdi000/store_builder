import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/Logo";

/** The colored half of the pages without a menu. On a phone only the logo is left of it. */
export function ColoredSide({ children }: { children?: ReactNode }) {
  return (
    <div className="glow welcome">
      <Link href="/" className="home-link">
        <Logo />
      </Link>
      {children && <div className="welcome-text">{children}</div>}
    </div>
  );
}
