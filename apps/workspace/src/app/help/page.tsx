import type { Metadata } from "next";
import Link from "next/link";
import { Frame } from "@/components/Frame";
import { TopBar } from "@/components/TopBar";
import type { WorkspaceListItem } from "@/lib/api";
import { thisLanguage } from "@/lib/here";
import { readOperator } from "@/lib/legal";
import { findUser, load } from "@/lib/session";

export const metadata: Metadata = { title: "Help" };

/** Short answers, in the order in which people need them. Each names the page as the menu does. */
const ANSWERS = [
  ["How do I make a store?", "Describe your idea. The AI suggests a plan, a brand, and products. You change what you like and approve it, then your store is built. The menu shows which step comes next."],
  ["Who can see my store before I publish it?", "Only you, and the helpers that you invited. Shoppers can open it once you press “Publish”."],
  ["How do shoppers pay me?", "Directly, for example with a mobile money service or in cash. You choose the ways under “Payment and delivery”. Store Builder never receives the money. A new store takes only test orders, and you can ask for real ones on the same page."],
  ["Somebody has ordered. What do I do?", "Open “Orders”, then the order. At the top it says what to do now."],
  ["How do I change a price or a product?", "Open “Products” and press “Edit”. Shoppers see changes to an approved product at once."],
  ["How do I change how my store looks?", "Open “Change the look” and say what you want. You see the result first. Shoppers see it once you accept it and publish."],
  ["The AI did not manage it. Is something lost?", "No. Everything is saved. Try again, or write it yourself."],
  ["Can somebody help me with my store?", "Yes. Invite up to 5 people under “Helpers”. Each gets an account of their own, so never share your password."],
  ["How do I close or delete my store?", "Open “Publish”. Offline can be undone at any time. After deleting, you have 14 days to change your mind."],
] as const;

export default async function HelpPage() {
  const [user, { language }] = await Promise.all([findUser(), thisLanguage()]);
  const operator = readOperator(process.env);
  const page = (
    <main className="page products-page slim">
      <h1>Help</h1>
      <p className="lead">Short answers to what people ask most.</p>
      {ANSWERS.map(([question, answer]) => (
        <details key={question} className="card">
          <summary>{question}</summary>
          <p>{answer}</p>
        </details>
      ))}
      {operator && <p>Your question is not here? <Link href="/contact">Write to us</Link>.</p>}
    </main>
  );
  if (!user) return <><TopBar user={null} />{page}</>;
  return <Frame user={user} stores={await load<WorkspaceListItem[]>("/workspaces")} language={language} title="Help">{page}</Frame>;
}
