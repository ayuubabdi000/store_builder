import { config } from "@/lib/config";
import { Hero } from "@/sections/Hero";

export default function HomePage() {
  return <Hero headline={config.home.headline} tagline={config.brand.tagline} />;
}
