/** Delivery, paying, and returns, before the cart. It is here, so that no design can change what it says. */

import { price } from "./catalog";
import { getSelling } from "./commerce";
import { t } from "./text";

export async function BeforeBuying({ slug }: { slug: string }) {
  const selling = await getSelling();
  if (!selling) return null;
  const { delivery_from_minor: from, delivery_to_minor: to, collect, ways_to_pay, return_days, currency } = selling;
  const delivery = [
    from === null ? null : from > 0 ? t.deliveryFrom(price(from, currency)) : to ? t.deliveryUpTo(price(to, currency)) : t.deliveryFree,
    collect ? t.orCollect : null,
  ].filter((one) => one !== null);
  const ways = ways_to_pay.map((one) => (one === "cash" ? t.cash : one));
  return (
    <a className="know" href={`/-/info?product=${encodeURIComponent(slug)}`} rel="nofollow">
      <span>{delivery.join(", ")}</span>
      <span>{t.payWith(ways)}</span>
      <span>{return_days > 0 ? t.returnWithin(return_days) : t.noReturn}</span>
      <strong>{t.moreAboutIt}</strong>
    </a>
  );
}
