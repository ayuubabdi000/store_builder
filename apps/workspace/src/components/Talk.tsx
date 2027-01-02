import Link from "next/link";
import type { ReactNode } from "react";
import { Icon } from "@/components/Icon";
import { firstGoods } from "@/components/ShopSketch";
import { StoreSide } from "@/components/StoreSide";
import type { Brand, Brief, BusinessPlan, Catalog, Logo } from "@/lib/api";
import { loadIfPossible } from "@/lib/session";

const ORDER = ["brief", "plan", "brand", "products", "store"] as const;
type Step = (typeof ORDER)[number];

/**
 * One page of the talk in which a store is made: first what was decided already, then this step, and the store beside it.
 * Owners who sell already have steps of their own, so nothing is said of an idea.
 */
export async function Talk({ path, step, own, children }: { path: string; step: Step; own?: boolean; children: ReactNode }) {
  const at = ORDER.indexOf(step);
  const [brief, plan, brand, catalog, logo] = await Promise.all([
    own ? null : loadIfPossible<Brief>(`${path}/brief`),
    own ? null : loadIfPossible<BusinessPlan | null>(`${path}/brief/summary`),
    loadIfPossible<Brand | null>(`${path}/brand`),
    loadIfPossible<Catalog>(`${path}/products`),
    loadIfPossible<Logo | null>(`${path}/logo`),
  ]);
  const count = catalog?.products.filter((one) => one.approved).length ?? 0;
  const told = [
    at > 0 && brief?.description && (
      <li key="idea" className="me">
        <span className="hidden-label">You said: </span>
        <span>{brief.description}</span>
        <Link href={`${path}/brief`} prefetch={false}>Change it</Link>
      </li>
    ),
    at > 1 && plan?.confirmed_at && (
      <li key="plan">
        <Icon name="check" />
        <span><strong>Plan confirmed</strong> <span>{plan.identity.customers}</span></span>
        <Link href={`${path}/generate`} prefetch={false}>Open<span className="hidden-label"> the plan</span></Link>
      </li>
    ),
    !own && at > 2 && brand?.approved && (
      <li key="brand">
        <Icon name="check" />
        <span><strong>Brand approved</strong> <span>{brand.name}</span></span>
        <Link href={`${path}/brand`} prefetch={false}>Open<span className="hidden-label"> the brand</span></Link>
      </li>
    ),
    !own && at > 3 && catalog?.approved && (
      <li key="products">
        <Icon name="check" />
        <span><strong>Products approved</strong> <span>{count === 1 ? "1 product" : `${count} products`}</span></span>
        <Link href={`${path}/products`} prefetch={false}>Open<span className="hidden-label"> the products</span></Link>
      </li>
    ),
  ].filter(Boolean);
  return (
    <main className="page talk-page">
      <StoreSide path={path} first={{ brand, logo, goods: firstGoods(catalog?.products ?? []), name: plan?.identity.name || brief?.business_name }}>
        {told.length > 0 && <ol className="told" aria-label="What you decided so far">{told}</ol>}
        {children}
      </StoreSide>
    </main>
  );
}
