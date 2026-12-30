import { redirect } from "next/navigation";
import { Icon } from "@/components/Icon";
import { IdeaBox } from "@/components/IdeaBox";
import { TopBar } from "@/components/TopBar";
import { findUser, openExample, openPrices } from "@/lib/session";
import { HOW } from "@/lib/texts";

export default async function HomePage() {
  if (await findUser()) redirect("/workspaces");
  const [prices, example] = await Promise.all([openPrices(), openExample()]);
  return (
    <>
      <div className="glow hero">
        <TopBar user={null} prices={prices ? "Prices" : undefined} />
        <main>
          <h1>Your idea, open for business</h1>
          <p>Describe the store you want. Store Builder helps you make it real.</p>
          <IdeaBox signedIn={false} />
        </main>
      </div>
      {example && (
        <section className="page finished" aria-labelledby="finished">
          <div>
            <h2 id="finished" className="big">These words became a store</h2>
            <a className="pill" href={example.url} target="_blank" rel="noreferrer">Open {example.name}</a>
          </div>
          <blockquote className="lines">{example.idea}</blockquote>
        </section>
      )}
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
