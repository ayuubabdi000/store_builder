import { askOperator } from "@/lib/operator";
import { OperatorForm } from "../OperatorForm";
import { Overview, ProofPage } from "../Overview";

const NAMES: Record<string, string> = {
  stores: "Stores",
  online: "Stores online",
  ai: "AI work a month",
  searches: "Searches a month",
  pictures: "Pictures a month",
};

export default async function SettingsPage() {
  const found = await askOperator<{ limits: Record<string, number>; sign_up: string }>("/settings");
  if ("needs" in found) return <ProofPage />;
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
        <p>Closed. New people need an invitation from you.</p>
      </section>
    </Overview>
  );
}
