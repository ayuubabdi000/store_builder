import Link from "next/link";
import { config } from "@/lib/config";
import { t } from "@/lib/text";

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
          {commerce.delivery_area && <p>{t.deliveryArea}: {commerce.delivery_area}</p>}
          <p>
            <Link href="/products">{t.shopAll}</Link> <Link href="/about">{t.about}</Link>
          </p>
        </div>
      </div>
    </footer>
  );
}
