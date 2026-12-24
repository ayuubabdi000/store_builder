import type { ReactNode } from "react";
import type { Product } from "@/lib/catalog";
import { getProducts } from "@/lib/commerce";
import { config, type Section } from "@/lib/config";
import { About } from "@/sections/About";
import { Banner } from "@/sections/Banner";
import { Collections } from "@/sections/Collections";
import { Featured } from "@/sections/Featured";
import { Hero } from "@/sections/Hero";

function show(section: Section, products: Product[]): ReactNode {
  switch (section.type) {
    case "hero":
      return <Hero key="hero" section={section} />;
    case "featured":
      return <Featured key="featured" section={section} products={products} />;
    case "collections":
      return <Collections key="collections" section={section} products={products} />;
    case "banner":
      return <Banner key="banner" section={section} />;
    case "about":
      return <About key="about" section={section} />;
  }
}

export default async function HomePage() {
  const products = await getProducts();
  return (
    <>
      {config.home[0]?.type !== "hero" && <h1 className="hidden">{config.brand.name}</h1>}
      {config.home.map((section) => show(section, products))}
    </>
  );
}
