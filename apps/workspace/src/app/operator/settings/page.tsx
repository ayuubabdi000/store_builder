import type { Metadata } from "next";
import { askOperator } from "@/lib/operator";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";

export const metadata: Metadata = { title: "Settings" };

const NAMES: Record<string, string> = {
  stores: "Stores",
  online: "Stores online",
  ai: "AI work a month",
  searches: "Searches a month",
  pictures: "Pictures a month",
};

export default async function SettingsPage() {
  const found = await askOperator<{ limits: Record<string, number>; sign_up: "closed" | "open"; closed_itself: boolean }>("/settings");
  if ("needs" in found) return <ProofPage />;
  const isOpen = found.data.sign_up === "open";
  return (
    <Overview here="Settings" title="Settings">
      <section className="card" aria-labelledby="limits">
        <h2 id="limits">Normal limits for each owner</h2>
        <OperatorForm
          method="PUT"
          path="/settings"
          inside="limits"
          fields={Object.entries(found.data.limits).map(([name, value]) => ({ name, label: NAMES[name] ?? name, type: "number", value }))}
          button="Save limits"
        />
      </section>
      <section className="card" aria-labelledby="sign-up">
        <h2 id="sign-up">Sign-up</h2>
        {found.data.closed_itself && (
          <p className="notice">
            <strong>It closed itself</strong>, because more than 200 people signed up within an hour. Look at the new accounts, and then
            open or close it here.
          </p>
        )}
        <p>
          {isOpen
            ? "Open. Everybody can make an account, and finishes with a link that we send to their address. Who does not open it within 7 days is deleted."
            : "Closed. New people need an invitation from you."}
        </p>
        {(!isOpen || found.data.closed_itself) && (
          <>
            <p className="hint">Open it only when every point of &quot;Before open sign-up&quot; in docs/acceptance.md is done.</p>
            <OperatorForm
              method="PUT"
              path="/settings"
              more={{ sign_up: "open" }}
              button="Open sign-up"
              quiet
              sure="Can everybody make an account from now on?"
            />
          </>
        )}
        {(isOpen || found.data.closed_itself) && (
          <OperatorForm method="PUT" path="/settings" more={{ sign_up: "closed" }} button={isOpen ? "Close sign-up" : "Keep it closed"} />
        )}
      </section>
    </Overview>
  );
}
