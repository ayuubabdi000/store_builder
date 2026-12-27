import Link from "next/link";
import { t } from "@/lib/text";

export default function NotFound() {
  return (
    <div className="wide section empty">
      <h1>{t.notFound}</h1>
      <p>{t.notFoundText}</p>
      <Link className="button" href="/products">
        {t.seeAll}
      </Link>
    </div>
  );
}
