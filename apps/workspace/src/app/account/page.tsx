import type { Metadata } from "next";
import Link from "next/link";
import { Frame } from "@/components/Frame";
import { LanguageSwitch } from "@/components/LanguageSwitch";
import type { Account, Credits, Device, SecondStep, WorkspaceListItem } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { dayIn, fill } from "@/lib/language";
import { load, requireUser } from "@/lib/session";
import { AccountWork } from "./AccountWork";
import { DevicesCard, SecondStepCard } from "./SafetyWork";

export const generateMetadata = async (): Promise<Metadata> => ({ title: (await thisLanguage()).t.account.title });

export default async function AccountPage() {
  const user = await requireUser();
  const [account, credits, stores, accesses, second, devices, { language, languages, t }] = await Promise.all([
    load<Account>("/account"),
    load<Credits>("/account/credits"),
    load<WorkspaceListItem[]>("/workspaces"),
    load<{ at: string; store: string; reason: string }[]>("/account/accesses"),
    load<SecondStep>("/account/second-step"),
    load<Device[]>("/account/sessions"),
    thisLanguage(),
  ]);
  return (
    <Frame user={user} stores={stores} language={language} title="Your account">
      <main className="page products-page slim" lang={language}>
        <div className="title-row">
          <h1>{t.account.title}</h1>
          <LanguageSwitch language={language} languages={languages} signedIn />
        </div>
        {language !== "en" && <p className="hint">{t.onlyEnglish}</p>}
        <p>
          <span className="address">{account.email}</span>,{" "}
          {fill(t.account.since, { date: dayIn(language, account.created_at) })}
        </p>
        <p><Link href="/account/plan" prefetch={false}>{t.plan.open}</Link></p>
        {credits.on && <p><Link href="/account/credits" prefetch={false}>{t.credits.open}</Link></p>}
        <AccountWork
          account={account}
          language={language}
          deleteDay={account.delete_at && dayIn(language, account.delete_at)}
          secondStep={second.on_since !== null}
          creditsOn={credits.on}
          safety={
            <>
              <SecondStepCard state={second} language={language} />
              <DevicesCard devices={devices} language={language} />
            </>
          }
        />
        <section className="card" aria-labelledby="accesses">
          <h2 id="accesses">{t.account.accessTitle}</h2>
          <p>{t.account.accessText}</p>
          {accesses.length === 0 ? (
            <p className="hint">{t.account.accessNone}</p>
          ) : (
            <ul>
              {accesses.map((one) => (
                <li key={one.at}>
                  {dayIn(language, one.at)}, {one.store}: {one.reason}
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </Frame>
  );
}
