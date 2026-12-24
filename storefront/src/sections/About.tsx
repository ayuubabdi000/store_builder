import Link from "next/link";
import type { Section } from "@/lib/config";

export function About({ section }: { section: Section }) {
  return (
    <section className="wide section narrow">
      <h2>{section.heading}</h2>
      {section.text && <p>{section.text}</p>}
      <Link href="/about">Read more about us</Link>
    </section>
  );
}
