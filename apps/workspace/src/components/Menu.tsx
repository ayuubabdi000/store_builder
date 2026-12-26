import Link from "next/link";
import { Icon } from "@/components/Icon";
import { Logo } from "@/components/Logo";
import { SignOutButton } from "@/components/SignOutButton";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import type { StoreSteps, User, WorkspaceListItem } from "@/lib/api";
import { COUNTED, nextPage, STEPS } from "@/lib/steps";

type Props = {
  user: User;
  stores: WorkspaceListItem[];
  /** The open store, if there is one. Its steps are null when they could not be read. */
  open: { id: string; name: string; here: string | undefined; steps: StoreSteps["steps"] | null } | null;
  /** On a page that is neither a store nor the list of stores. */
  elsewhere?: boolean;
  /** Called after a choice, also when that page is open already. */
  chosen?: () => void;
};

const WORDS = { done: "done", waiting: "waiting for you", locked: "not possible yet", open: "" };

/** The same menu for computers and for phones. Steps that are not possible yet explain themselves on their page. */
export function Menu({ user, stores, open, elsewhere, chosen }: Props) {
  const others = stores.filter((store) => store.id !== open?.id);
  return (
    <>
      <Link href="/workspaces#new" className="pill" prefetch={false} onClick={chosen}>
        <Icon name="plus" /> New store
      </Link>
      {open && (
        <nav aria-label="Steps">
          <span className="over">{open.name}</span>
          <ol>
            {STEPS.map(({ id, name, page, icon }) => {
              const step = open.steps?.find((one) => one.id === id);
              const count = step?.count != null ? COUNTED[id]?.(step.count) : undefined;
              const state = step?.state ?? "open";
              return (
                <li key={id}>
                  <Link
                    href={`/workspaces/${open.id}/${page}`}
                    prefetch={false}
                    aria-current={open.here === id ? "page" : undefined}
                    data-state={state}
                    onClick={chosen}
                  >
                    <Icon name={icon} />
                    <span>{name}</span>
                    <span className="sign">
                      {count}
                      {state === "done" && <Icon name="check" />}
                      {state === "locked" && <Icon name="lock" />}
                      {state === "waiting" && <span className="dot" />}
                      {WORDS[state] && <span className="hidden-label">{WORDS[state]}</span>}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ol>
        </nav>
      )}
      <nav aria-label="Stores">
        <ul>
          <li>
            <Link href="/workspaces" prefetch={false} aria-current={open || elsewhere ? undefined : "page"} onClick={chosen}>
              <Icon name="home" /> <span>All stores</span>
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
      <div className="foot appearance">
        <span>Appearance</span>
        <ThemeSwitch />
      </div>
      <div className="foot">
        <Link
          href="/account"
          className="email"
          title={user.email}
          prefetch={false}
          aria-current={elsewhere ? "page" : undefined}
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
      {children}
    </div>
  );
}
