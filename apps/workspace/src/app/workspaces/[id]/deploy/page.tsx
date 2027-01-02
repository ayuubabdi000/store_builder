import type { Metadata } from "next";
import Link from "next/link";
import { RealNote } from "@/components/RealNote";
import { RoomNote } from "@/components/RoomNote";
import { RuleNotes } from "@/components/RuleNotes";
import type { Account, DeleteNow, Deployments, Domain, Job, Plan, RuleQuestion, Selling, StoreContact, StoreSteps, StoreVersion, Workspace } from "@/lib/api";
import { load, loadIfPossible, requireUser } from "@/lib/session";
import { ContactForm } from "./ContactForm";
import { DeleteStore } from "./DeleteStore";
import { DeployWork } from "./DeployWork";
import { OwnAddress } from "./OwnAddress";

export const metadata: Metadata = { title: "Publish" };

export default async function DeployPage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  const [jobs, versions, deployments, steps, account, contact, questions, domain, plan, now, selling] = await Promise.all([
    load<Job[]>(`${path}/jobs`),
    load<StoreVersion[]>(`${path}/versions`),
    load<Deployments>(`${path}/deployments`),
    loadIfPossible<StoreSteps>(`${path}/steps`),
    load<Account>("/account"),
    load<StoreContact>(`${path}/contact`),
    loadIfPossible<RuleQuestion[]>(`${path}/reviews`),
    loadIfPossible<Domain>(`${path}/domain`),
    loadIfPossible<Plan>("/account/plan"),
    loadIfPossible<DeleteNow>(`${path}/deletion/now`),
    loadIfPossible<Selling>(`${path}/selling`),
  ]);
  const { name } = steps ?? (await load<Workspace>(path));
  return (
    <main className="page products-page slim">
      <h1>Publish</h1>
      <p>Put your store at an address that anyone can open.</p>
      <RuleNotes path={path} first={questions} />
      {plan && deployments.available && !deployments.delete_at && !deployments.waits && <RoomNote plan={plan} mail={account.mail} language="en" publishing />}
      {deployments.delete_at ? null : versions[0] ? (
        <DeployWork
          key={deployments.closed_for.join()}
          path={path}
          version={versions[0]}
          firstJob={jobs[0]}
          firstDeployments={deployments}
          account={account}
          contact={contact.contact ?? contact.automatic}
          name={name}
        />
      ) : (
        <section className="card" aria-labelledby="missing">
          <h2 id="missing">Create your store first</h2>
          <p>
            You can publish it once it is built and checked. Go to{" "}
            <Link href={`${path}/preview`}>your store</Link>.
          </p>
        </section>
      )}
      {selling && deployments.url && !deployments.is_example && deployments.closed_for.length === 0 && <RealNote path={path} selling={selling} />}
      {!deployments.delete_at && <ContactForm path={path} first={contact} />}
      {domain && domain.offered && domain.old && !deployments.delete_at && <OwnAddress path={path} first={domain} />}
      <DeleteStore path={path} name={name} deleteAt={deployments.delete_at} now={now} />
    </main>
  );
}
