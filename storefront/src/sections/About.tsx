import Link from "next/link";
import type { Section } from "@/lib/config";
import { t } from "@/lib/text";

export function About({ section }: { section: Section }) {
  return (
    <section className="wide section narrow">
      <h2>{section.heading}</h2>
      {section.text && <p>{section.text}</p>}
      <Link href="/about">{t.readMore}</Link>
    </section>
  );
}
