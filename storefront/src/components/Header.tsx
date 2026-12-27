import Link from "next/link";
import { config, menuAddress } from "@/lib/config";
import { t } from "@/lib/text";
import { CartLink } from "./cart/CartLink";
import { Menu } from "./Menu";

export function Header() {
  const links = config.navigation.map((item) => ({ label: item.label, address: menuAddress(item) }));
  return (
    <header className="header">
      <div className="wide header-row">
        <Link className="store-name" href="/">
          {config.brand.name}
        </Link>
        <Menu links={links} />
        <div className="tools">
          <Link href="/search">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7" />
              <path d="m20 20-4-4" />
            </svg>
            <span className="tool-name">{t.search}</span>
          </Link>
          <CartLink />
        </div>
      </div>
    </header>
  );
}
