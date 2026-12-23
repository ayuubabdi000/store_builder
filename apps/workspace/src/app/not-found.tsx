import Link from "next/link";
import { Logo } from "@/components/Logo";

export default function NotFoundPage() {
  return (
    <main className="account alone">
      <Logo />
      <h1>We could not find that page</h1>
      <p>
        <Link href="/workspaces">Go to your stores</Link>
      </p>
    </main>
  );
}
