import Link from "next/link";
import { ColoredSide } from "@/components/ColoredSide";
import { findUser } from "@/lib/session";

export default async function NotFoundPage() {
  const user = await findUser().catch(() => null);
  return (
    <main className="split">
      <ColoredSide />
      <div className="account">
        <h1>We could not find that page</h1>
        <p>The address may have a mistake in it, or the page is not there any more. Nothing of yours is lost.</p>
        {user ? <Link className="pill" href="/workspaces">Go to your stores</Link> : <Link className="pill" href="/">Go to the front page</Link>}
      </div>
    </main>
  );
}
