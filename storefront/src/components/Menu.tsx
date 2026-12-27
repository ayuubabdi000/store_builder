"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { t } from "@/lib/text";

export function Menu({ links }: { links: { label: string; address: string }[] }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [path]);

  return (
    <>
      <button
        type="button"
        className="menu-button"
        aria-expanded={open}
        aria-controls="menu"
        onClick={() => setOpen(!open)}
      >
        {open ? t.close : t.menu}
      </button>
      <nav id="menu" aria-label={t.mainMenu} className={open ? "menu open" : "menu"}>
        {links.map(({ label, address }) => (
          <Link key={address + label} href={address} aria-current={path === address ? "page" : undefined}>
            {label}
          </Link>
        ))}
      </nav>
    </>
  );
}
