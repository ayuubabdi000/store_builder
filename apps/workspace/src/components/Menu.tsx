import Link from "next/link";
import { Icon } from "@/components/Icon";
import { Logo } from "@/components/Logo";
import { SignOutButton } from "@/components/SignOutButton";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import type { StoreSteps, User, WorkspaceListItem } from "@/lib/api";
import { ADMIN, COUNTED, FIRST_RARE, isRunning, nextPage, pagesFor } from "@/lib/steps";

type Props = {
  user: User;
  stores: WorkspaceListItem[];
  /** The open store, if there is one. Its steps are null when they could not be read. */
  open: {
    id: string;
    name: string;
    here: string | undefined;
    /** The pages for running the store are open, not those for making it. */
    admin: boolean;
    steps: StoreSteps["steps"] | null;
    helps: WorkspaceListItem["helps"];
    /** The owner sold already, so the menu has other steps. */
    own: boolean;
  } | null;
  /** On a page that is neither a store nor the list of stores. */
  elsewhere?: boolean;
  /** The help page is open. */
  help?: boolean;
  /** Called after a choice, also when that page is open already. */
  chosen?: () => void;
};

const WORDS = { done: "done", waiting: "waiting for you", locked: "not possible yet", open: "" };

/** The same menu for computers and for phones. Steps that are not possible yet explain themselves on their page. */
export function Menu({ user, stores, open, elsewhere, help, chosen }: Props) {
  const others = stores.filter((store) => store.id !== open?.id);
  // Possible once the store was published.
  const orders = open?.steps?.find((one) => one.id === "orders");
  const published = isRunning(open?.steps);
  const runs = open && !open.helps && !open.admin && published;
  const pages = open ? pagesFor(open.helps, open.admin, published, open.own) : [];
  // Running a store has many pages. Those for every day come first, and "More" has the others.
  const rare = open?.admin && !open.helps ? pages.findIndex((one) => one.id === FIRST_RARE) : -1;
  const daily = rare < 0 ? pages.length : rare;
  const entry = ({ id, name, page, icon }: (typeof pages)[number]) => {
    const step = open?.steps?.find((one) => one.id === id);
    const count = step?.count != null ? COUNTED[step.id]?.(step.count) : undefined;
    const state = step?.state ?? "open";
    return (
      <li key={id}>
        <Link
          href={`/workspaces/${open?.id}/${page}`}
          prefetch={false}
          aria-current={open?.here === id ? "page" : undefined}
          data-state={state}
          onClick={chosen}
        >
          <Icon name={icon} />
          <span>{name}</span>
          <span className="sign">
            {count}
            {state === "done" && !open?.admin && <Icon name="check" />}
            {state === "locked" && <Icon name="lock" />}
            {state === "waiting" && <span className="dot" />}
            {WORDS[state] && <span className="hidden-label">{WORDS[state]}</span>}
          </span>
        </Link>
      </li>
    );
  };
  return (
    <>
      {runs && (
        <Link href={`/workspaces/${open.id}/${ADMIN[0]!.page}`} className="begin" prefetch={false} onClick={chosen}>
          <Icon name="shop" /> Run your store
          {orders?.count != null && <span className="news">{COUNTED.orders?.(orders.count)}</span>}
        </Link>
      )}
      {!open?.admin && (
        <Link href="/workspaces#new" className="begin" prefetch={false} onClick={chosen}>
          <Icon name="plus" /> New store
        </Link>
      )}
      {open && (
        <nav aria-label={open.admin || open.helps ? "Admin" : "Steps"}>
          <span className="over">{open.name}</span>
          <ol>{pages.slice(0, daily).map(entry)}</ol>
          {pages.length > daily && (
            <details className="more-pages" open={pages.slice(daily).some((one) => one.id === open.here)}>
              <summary><Icon name="next" /> More</summary>
              <ol>{pages.slice(daily).map(entry)}</ol>
            </details>
          )}
        </nav>
      )}
      {open?.admin && !open.helps && (
        <Link href={`/workspaces/${open.id}/${open.own ? "own/look" : "preview"}`} className="begin" prefetch={false} onClick={chosen}>
          <Icon name="change" /> Edit your store
        </Link>
      )}
      <nav aria-label="Stores">
        <ul>
          <li>
            <Link href="/workspaces" prefetch={false} aria-current={open || elsewhere ? undefined : "page"} onClick={chosen}>
              <Icon name="home" /> <span>All stores</span>
            </Link>
          </li>
          <li>
            <Link href="/help" prefetch={false} aria-current={help ? "page" : undefined} onClick={chosen}>
              <Icon name="help" /> <span>Help</span>
            </Link>
          </li>
        </ul>
        {others.length > 0 && (
          <>
            <span className="over">{open ? "Your other stores" : "Open a store"}</span>
            <ul>
              {others.map((store) => (
                <li key={store.id}>
                  <Link href={`/workspaces/${store.id}/${nextPage(store)}`} prefetch={false} onClick={chosen}>
                    <Icon name="shop" /> <span>{store.name}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}
      </nav>
      <div className="foot">
        <span className="face" aria-hidden="true">{user.email[0]?.toUpperCase()}</span>
        <Link
          href="/account"
          className="email"
          title={user.email}
          prefetch={false}
          aria-current={elsewhere && !help ? "page" : undefined}
          onClick={chosen}
        >
          <strong>Your account</strong>
          <span>{user.email}</span>
        </Link>
        <SignOutButton />
      </div>
    </>
  );
}

export function MenuTop({ children }: { children?: React.ReactNode }) {
  return (
    <div className="menu-top">
      <Link href="/workspaces" className="home-link" prefetch={false}>
        <Logo />
      </Link>
      <ThemeSwitch />
      {children}
    </div>
  );
}
