import type { Metadata } from "next";
import { headers } from "next/headers";
import type { ReactNode } from "react";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { CartProvider } from "@/lib/cart";
import { config } from "@/lib/config";
import "@/lib/fonts";
import { TestNotice } from "@/lib/TestNotice";
import { language, t } from "@/lib/text";
import { tabIcon, theme } from "@/lib/theme";
import "@/styles/globals.css";
import "@/styles/store.css";

const { brand } = config;

export const dynamic = "force-dynamic"; // products are read on every visit, never while building

export async function generateMetadata(): Promise<Metadata> {
  // The program that shows this store knows its address. Messengers need the complete one for pictures.
  const address = (await headers()).get("x-store-address") ?? "";
  const picture = config.home.find((section) => section.image)?.image;
  return {
    metadataBase: URL.canParse(address) ? new URL(address) : null,
    title: { default: brand.name, template: `%s | ${brand.name}` },
    description: brand.tagline,
    icons: { icon: tabIcon(brand.name, brand.colors) },
    openGraph: {
      type: "website",
      siteName: brand.name,
      title: brand.name,
      description: brand.tagline,
      images: picture ? [{ url: `/images/${picture.id}`, alt: picture.alt }] : [],
    },
    // A test store does not belong in search results. A real one only if its owner wants it.
    robots: { index: config.listed === true },
  };
}

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang={language} data-real={config.real ? "yes" : undefined} data-look={config.look} style={theme(brand.colors, brand.font)}>
      <body>
        <a className="skip" href="#content">
          {t.skip}
        </a>
        <TestNotice />
        <CartProvider>
          <Header />
          <main id="content">{children}</main>
          <Footer />
        </CartProvider>
      </body>
    </html>
  );
}
