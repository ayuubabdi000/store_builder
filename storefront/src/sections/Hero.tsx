import Link from "next/link";
import { StorePicture } from "@/components/Picture";
import type { Section } from "@/lib/config";

export function Hero({ section }: { section: Section }) {
  return (
    <section className={section.image ? "wide hero with-picture" : "wide hero"}>
      <div>
        <h1>{section.heading}</h1>
        {section.text && <p>{section.text}</p>}
        <Link className="button" href="/products">
          Shop now
        </Link>
      </div>
      {section.image && <StorePicture image={section.image} />}
    </section>
  );
}
