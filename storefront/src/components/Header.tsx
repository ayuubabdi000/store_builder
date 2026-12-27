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
          <Link href="/search">{t.search}</Link>
          <CartLink />
        </div>
      </div>
    </header>
  );
}
