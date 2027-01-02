"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { AgreeTerms } from "@/components/AgreeTerms";
import { Icon } from "@/components/Icon";
import { Menu, MenuTop } from "@/components/Menu";
import { callApi, type StoreSteps, type User, type WorkspaceListItem } from "@/lib/api";
import { dayIn, fill, textsFor, type Language } from "@/lib/language";
import { adminPages, isRunning, onNews, OWN, OWN_MORE, STEPS } from "@/lib/steps";
import { NEAR, TROUBLE } from "@/lib/texts";

const TOGETHER = 150; // several pieces of news at once need only one look
const WIDE = "(min-width: 53.75em)"; // the same as in globals.css

type PlanNote = { state: "runs" | "late" | "stopped"; until: string; day: string };
type Near = { what: string; used: number; limit: number };

type Props = {
  user: User;
  stores: WorkspaceListItem[];
  /** The open store, with its steps, or null if they could not be read. */
  store?: { id: string; first: StoreSteps | null };
  /** For what everybody must understand. The menu is in English. */
  language: Language;
  /** The name of a page that belongs to no store. */
  title?: string;
  children: ReactNode;
};

/** The menu and the top bar around an owner's pages. It stays while the pages inside it change. */
export function Frame({ user, stores, store, language, title, children }: Props) {
  const path = usePathname();
  const { plan: words, credits, account } = textsFor(language);
  const phone = useRef<HTMLDialogElement>(null);
  const [state, setState] = useState(store?.first ?? null);
  const [trouble, setTrouble] = useState<string[]>([]);
  const [near, setNear] = useState<Near[]>([]);
  const [creditsFrom, setCreditsFrom] = useState<string | null>(null);
  const [dearer, setDearer] = useState<string | null>(null);
  const [few, setFew] = useState<number | null>(null);
  const [suppliers, setSuppliers] = useState<{ store: string; count: number }[]>([]);
  const [plan, setPlan] = useState<PlanNote | null>(null);
  const [silent, setSilent] = useState(false);
  const id = store?.id;

  // Whether something that the owner needs has stopped. Without an answer the page says nothing.
  useEffect(() => {
    let left = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const look = () => void callApi<{ trouble: string[]; address_silent?: boolean; near?: Near[]; plan?: Omit<PlanNote, "day"> | null; credits?: { left: number } | null; dearer?: { begins: string } | null; credits_from?: { begins: string } | null; suppliers?: { store: string; count: number }[] }>("GET", "/notes").then((notes) => {
      if (left || !notes.ok) return;
      setTrouble(notes.data.trouble);
      setSilent(notes.data.address_silent ?? false);
      setNear(notes.data.near ?? []);
      setSuppliers(notes.data.suppliers ?? []);
      setFew(notes.data.credits?.left ?? null);
      setCreditsFrom(notes.data.credits_from ? dayIn(language, notes.data.credits_from.begins) : null);
      setDearer(notes.data.dearer ? dayIn(language, notes.data.dearer.begins) : null);
      const ends = notes.data.plan;
      setPlan(ends ? { ...ends, day: dayIn(language, ends.until) } : null);
    });
    look();
    // Work changes how many credits are left, so the note follows it as the menu does.
    const stop = onNews(() => {
      clearTimeout(timer);
      timer = setTimeout(look, TOGETHER);
    });
    return () => {
      left = true;
      clearTimeout(timer);
      stop();
    };
  }, [path, language]);

  // The menu follows the work without loading the page again.
  useEffect(() => {
    if (!id) return;
    let latest = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const look = async () => {
      const mine = ++latest;
      const steps = await callApi<StoreSteps>("GET", `/workspaces/${id}/steps`);
      // Old marks could be wrong, so without an answer there are none.
      if (mine === latest) setState(steps.ok ? steps.data : null);
    };
    const later = () => {
      clearTimeout(timer);
      timer = setTimeout(look, TOGETHER);
    };
    later();
    const stop = onNews(later);
    return () => {
      latest = -1;
      clearTimeout(timer);
      stop();
    };
  }, [id, path]);

  useEffect(() => {
    const wide = window.matchMedia(WIDE);
    const close = () => wide.matches && phone.current?.close();
    wide.addEventListener("change", close);
    return () => wide.removeEventListener("change", close);
  }, []);

  const mine = stores.find((one) => one.id === id);
  const own = mine?.way === "own" && !mine.helps;
  const [first, second] = path.split("/").slice(3);
  const page = first === "own" ? `own/${second}` : first;
  const steps = own ? OWN : STEPS;
  const find = (all: typeof STEPS) => all.findIndex((one) => page === one.page || page === one.also);
  const at = id ? find(steps) : -1;
  const step = steps[at] ?? (id && own ? OWN_MORE[find(OWN_MORE)] : undefined);
  const name = state?.name ?? stores.find((one) => one.id === id)?.name ?? "Your store";
  const helps = mine?.helps ?? null;
  const runs = isRunning(state?.steps);
  const admin = id ? adminPages(runs && !helps).find((one) => page === one.page) : undefined; // the address decides which menu is shown
  const open = id ? { id, name, helps, here: (admin ?? step)?.id, admin: Boolean(admin), own, steps: state?.steps ?? null } : null;
  const close = () => phone.current?.close();

  return (
    <div className="frame">
      <a href="#content" className="skip pill">Skip to content</a>
      <aside className="side" aria-label="Menu">
        <MenuTop />
        <Menu user={user} stores={stores} open={open} elsewhere={Boolean(title)} help={path === "/help"} />
      </aside>
      <div className="work">
        <header className="top">
          <button type="button" className="quiet menu-button" aria-haspopup="dialog" onClick={() => phone.current?.showModal()}>
            <Icon name="menu" /> Menu
          </button>
          {open && <span className="tag open-store">{name}</span>}
          <strong>{(admin ?? step)?.name ?? title ?? "Your stores"}</strong>
          {at >= 0 && !helps && !runs && !admin && <span className="hint">Step {at + 1} of {steps.length}</span>}
        </header>
        <div id="content" tabIndex={-1}>
          <div role="status">
            {plan && (
              <p className="service-note" lang={language}>
                {fill(plan.state === "runs" ? words.noteEnds : plan.state === "late" ? words.noteLate : words.noteStopped, { date: plan.day })}{" "}
                <Link href="/account/plan" prefetch={false}>{words.open}</Link>
              </p>
            )}
            {silent && (
              <p className="service-note" lang={language}>
                {account.silentNote} <Link href="/account" prefetch={false}>{account.silentOpen}</Link>
              </p>
            )}
            {trouble.map((name) => TROUBLE[name] && <p key={name} className="service-note">{TROUBLE[name]}</p>)}
            {creditsFrom && (
              <p className="service-note" lang={language}>
                {fill(credits.from, { date: creditsFrom })} <Link href="/account/plan" prefetch={false}>{credits.fromOpen}</Link>
              </p>
            )}
            {dearer && (
              <p className="service-note" lang={language}>
                {fill(credits.dearer, { date: dearer })} <Link href="/account/credits" prefetch={false}>{credits.dearerOpen}</Link>
              </p>
            )}
            {few !== null && (
              <p className="service-note" lang={language}>
                {fill(credits.few, { left: String(few) })} <Link href="/account/credits" prefetch={false}>{credits.open}</Link>
              </p>
            )}
            {suppliers.map((one) => (
              <p key={one.store} className="service-note">
                Something has changed at the suppliers of {stores.find(({ id }) => id === one.store)?.name ?? "one of your stores"}.{" "}
                <Link href={`/workspaces/${one.store}/products`} prefetch={false}>Look at your products</Link>
              </p>
            ))}
            {near.map(({ what, used, limit }) => (
              <p key={what} className="service-note">
                {NEAR[what]}: {used} of {limit} are used. <Link href="/account">See all your limits</Link>
              </p>
            ))}
          </div>
          {user.blocked && (
            <section className="card agree" aria-labelledby="blocked-title" lang={language}>
              <h2 id="blocked-title">{textsFor(language).account.blockedTitle}</h2>
              <p>{fill(textsFor(language).account.blocked, { reason: user.blocked })}</p>
            </section>
          )}
          {user.terms_needed && <AgreeTerms language={language} />}
          {children}
        </div>
      </div>
      <dialog
        ref={phone}
        className="side"
        aria-label="Menu"
        onClick={(event) => event.target === event.currentTarget && close()}
      >
        <div className="inside">
          <MenuTop>
            <button type="button" className="quiet" onClick={close}>Close</button>
          </MenuTop>
          <Menu user={user} stores={stores} open={open} elsewhere={Boolean(title)} help={path === "/help"} chosen={close} />
        </div>
      </dialog>
    </div>
  );
}
