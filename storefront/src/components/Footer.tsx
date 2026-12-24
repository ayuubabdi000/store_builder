import Link from "next/link";
import { config } from "@/lib/config";

export function Footer() {
  const { brand, commerce, footer } = config;
  return (
    <footer className="footer">
      <div className="wide footer-row">
        <div>
          <strong>{brand.name}</strong>
          {footer && <p>{footer}</p>}
        </div>
        <div>
          {commerce.delivery_area && <p>Delivery area: {commerce.delivery_area}</p>}
          <p>
            <Link href="/products">Shop all</Link> <Link href="/about">About</Link>
          </p>
        </div>
      </div>
    </footer>
  );
}
