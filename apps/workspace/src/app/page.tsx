import { redirect } from "next/navigation";
import { IdeaBox } from "@/components/IdeaBox";
import { TopBar } from "@/components/TopBar";
import { findUser } from "@/lib/session";

const steps = [
  ["Describe it", "Say what you sell, who it is for, and the style you like."],
  ["Shape it", "Review a suggested brand and products. Nothing goes ahead until you approve it."],
  ["Publish it", "Preview your store in private, then put it online when you are ready."],
];

export default async function HomePage() {
  if (await findUser()) redirect("/workspaces");
  return (
    <>
      <div className="glow hero">
        <TopBar user={null} />
        <main>
          <h1>Your idea, open for business</h1>
          <p>Describe the store you want. Store Builder helps you make it real.</p>
          <IdeaBox signedIn={false} />
        </main>
      </div>
      <section className="page" aria-labelledby="how">
        <h2 id="how" className="big">From a sentence to a store</h2>
        <ol className="steps">
          {steps.map(([title, text]) => (
            <li key={title}>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </section>
    </>
  );
}
