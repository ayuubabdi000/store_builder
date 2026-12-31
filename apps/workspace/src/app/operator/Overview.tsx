import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/Logo";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import { OperatorForm } from "./OperatorForm";

/** The address, its short name inside the program, and the words that the operator reads. */
type Page = readonly [path: string, id: string, name: string];
const FIRST: Page = ["", "Overview", "Overview"];
const GROUPS: readonly (readonly [string, readonly Page[]])[] = [
  ["Needs a decision", [["/requests", "Requests", "Real orders"], ["/reviews", "To decide", "Unclear goods"], ["/reports", "Reports", "Reported stores"], ["/product-reviews", "Reviews", "Reported reviews"]]],
  ["People", [["/accounts", "Accounts", "Accounts"]]],
  ["Money", [["/plans", "Plans", "Plans"], ["/earnings", "Earnings", "Earnings"]]],
  ["Store Builder", [["/servers", "Servers", "Servers"], ["/mail", "Emails", "Emails"], ["/rules", "Rules", "Rules"], ["/settings", "Settings", "Settings"], ["/record", "Record", "Record"]]],
];

function Pages({ here }: { here: string }) {
  const link = ([path, id, name]: Page) => (
    <Link key={path} href={`/operator${path}`} prefetch={false} aria-current={here === id ? "page" : undefined}>{name}</Link>
  );
  return (
    <>
      {link(FIRST)}
      {GROUPS.map(([title, pages]) => (
        <div key={title}>
          <span className="over">{title}</span>
          {pages.map(link)}
        </div>
      ))}
    </>
  );
}

/** The frame of the operator's pages. Used only after the server has said that it is the operator. */
export function Overview({ here, title, children }: { here: string; title: string; children: ReactNode }) {
  const name = [FIRST, ...GROUPS.flatMap(([, pages]) => pages)].find(([, id]) => id === here)?.[2] ?? title;
  return (
    <div className="operator">
      <header>
        <div className="menu-top">
          <Link href="/workspaces" className="home-link" prefetch={false}><Logo /></Link>
          <ThemeSwitch />
        </div>
        <nav aria-label="Overview"><Pages here={here} /></nav>
        <details>
          <summary>Menu: {name}</summary>
          <nav aria-label="Menu"><Pages here={here} /></nav>
        </details>
      </header>
      <main className="page products-page">
        <h1>{title}</h1>
        {children}
      </main>
    </div>
  );
}

/** Asks for the code of the authenticator app. */
export function ProofPage() {
  return (
    <div className="operator">
      <main className="page products-page slim">
        <h1>Show that it is you</h1>
        <section className="card" aria-label="Code">
          <OperatorForm
            path="/proof"
            fields={[{ name: "code", label: "Code from your authenticator app", hint: "Six digits. Each code works once.", least: 6 }]}
            button="Continue"
          />
        </section>
      </main>
    </div>
  );
}
