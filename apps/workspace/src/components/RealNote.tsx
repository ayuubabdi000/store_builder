import Link from "next/link";
import type { Selling } from "@/lib/api";

/** What an online store still needs before shoppers can really pay. Nothing once they can. */
export function RealNote({ path, selling }: { path: string; selling: Selling }) {
  const { takes, real } = selling;
  if (takes === "real" || takes === "example") return null;
  const [title, text, page, act] =
    real?.state === "given"
      ? [
          "One step before real orders",
          "You may take real orders, but shoppers still see the version from before. Update your store, look at it, and press “Publish”. This costs no credits.",
          "preview",
          "Update my store",
        ]
      : real?.state === "asked"
        ? ["Your question is waiting", "You asked for real orders. Somebody looks at your store first. Until then, nobody can pay you here.", "selling", "See my question"]
        : [
            takes === "tests" ? "Shoppers cannot pay you yet" : "Your store takes no orders now",
            "Say how shoppers pay you and where you deliver. Then ask for real orders on the same page.",
            "selling",
            "Payment and delivery",
          ];
  return (
    <section className="card" aria-labelledby="not-real">
      <h2 id="not-real">{title}</h2>
      <p>{takes === "tests" && real?.state !== "given" && "Your store is open, and it takes only test orders. "}{text}</p>
      <div className="actions"><Link className="pill" href={`${path}/${page}`}>{act}</Link></div>
    </section>
  );
}
