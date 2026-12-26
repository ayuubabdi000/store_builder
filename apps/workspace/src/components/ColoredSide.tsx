import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/Logo";
import { ThemeSwitch } from "@/components/ThemeSwitch";

/** The colored half of the pages without a menu. On a phone only the logo is left of it. */
export function ColoredSide({ children, more }: { children?: ReactNode; more?: ReactNode }) {
  return (
    <div className="glow welcome">
      <div className="menu-top">
        <Link href="/" className="home-link">
          <Logo />
        </Link>
        <div className="who">
          {more}
          <ThemeSwitch />
        </div>
      </div>
      {children && <div className="welcome-text">{children}</div>}
    </div>
  );
}
