import type { Metadata } from "next";
import { config } from "@/lib/config";

const { pages } = config;

export const metadata: Metadata = { title: "About" };

export default function AboutPage() {
  return (
    <div className="wide section narrow">
      <h1>{pages.about_heading}</h1>
      <p className="description">{pages.about_text}</p>
    </div>
  );
}
