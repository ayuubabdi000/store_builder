import { StorePicture } from "@/components/Picture";
import type { Section } from "@/lib/config";

export function Banner({ section }: { section: Section }) {
  return (
    <section className="wide section banner">
      {section.image && <StorePicture image={section.image} />}
      <div>
        <h2>{section.heading}</h2>
        {section.text && <p>{section.text}</p>}
      </div>
    </section>
  );
}
