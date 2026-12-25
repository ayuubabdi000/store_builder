import Link from "next/link";
import { ColoredSide } from "@/components/ColoredSide";

export default function NotFoundPage() {
  return (
    <main className="split">
      <ColoredSide />
      <div className="account">
        <h1>We could not find that page</h1>
        <Link className="pill" href="/workspaces">Go to your stores</Link>
      </div>
    </main>
  );
}
