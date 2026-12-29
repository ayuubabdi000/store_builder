import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "@/components/Logo";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import { OperatorForm } from "./OperatorForm";

const PAGES = [
  ["", "Overview"],
  ["/accounts", "Accounts"],
  ["/reports", "Reports"],
  ["/requests", "Requests"],
  ["/reviews", "To decide"],
  ["/product-reviews", "Reviews"],
  ["/rules", "Rules"],
  ["/plans", "Plans"],
  ["/earnings", "Earnings"],
  ["/servers", "Servers"],
  ["/settings", "Settings"],
  ["/record", "Record"],
] as const;

/** The frame of the operator's pages. Used only after the server has said that it is the operator. */
export function Overview({ here, title, children }: { here: string; title: string; children: ReactNode }) {
  return (
    <div className="operator">
      <header>
        <Link href="/workspaces" className="home-link" prefetch={false}><Logo /></Link>
        <nav aria-label="Overview">
          {PAGES.map(([path, name]) => (
            <Link key={path} href={`/operator${path}`} prefetch={false} aria-current={here === name ? "page" : undefined}>{name}</Link>
          ))}
        </nav>
        <ThemeSwitch />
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
