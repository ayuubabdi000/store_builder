import Link from "next/link";
import { config, menuAddress } from "@/lib/config";
import { Menu } from "./Menu";

export function Header() {
  const links = config.navigation.map((item) => ({ label: item.label, address: menuAddress(item) }));
  return (
    <header className="header">
      <div className="notice" role="note">
        {config.pages.notices.map((notice) => (
          <p key={notice}>{notice}</p>
        ))}
      </div>
      <div className="wide header-row">
        <Link className="store-name" href="/">
          {config.brand.name}
        </Link>
        <Menu links={links} />
      </div>
    </header>
  );
}
