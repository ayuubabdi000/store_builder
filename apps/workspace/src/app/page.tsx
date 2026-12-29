import { redirect } from "next/navigation";
import { Icon } from "@/components/Icon";
import { IdeaBox } from "@/components/IdeaBox";
import { TopBar } from "@/components/TopBar";
import { findUser, openPrices } from "@/lib/session";
import { HOW } from "@/lib/texts";

export default async function HomePage() {
  if (await findUser()) redirect("/workspaces");
  return (
    <>
      <div className="glow hero">
        <TopBar user={null} prices={(await openPrices()) ? "Prices" : undefined} />
        <main>
          <h1>Your idea, open for business</h1>
          <p>Describe the store you want. Store Builder helps you make it real.</p>
          <IdeaBox signedIn={false} />
        </main>
      </div>
      <section className="page" aria-labelledby="how">
        <h2 id="how" className="big">From a sentence to a store</h2>
        <ol className="steps">
          {HOW.map(([icon, title, text]) => (
            <li key={title}>
              <span className="mark">
                <Icon name={icon} />
              </span>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </section>
    </>
  );
}
