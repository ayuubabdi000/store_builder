import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { CartProvider } from "@/lib/cart";
import { config } from "@/lib/config";
import "@/lib/fonts";
import { TestNotice } from "@/lib/TestNotice";
import { tabIcon, theme } from "@/lib/theme";
import "@/styles/globals.css";
import "@/styles/store.css";

const { brand } = config;

export const dynamic = "force-dynamic"; // products are read on every visit, never while building
export const metadata: Metadata = {
  title: { default: brand.name, template: `%s | ${brand.name}` },
  description: brand.tagline,
  icons: { icon: tabIcon(brand.name, brand.colors) },
  robots: { index: false }, // a test store does not belong in search results
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" style={theme(brand.colors, brand.font)}>
      <body>
        <a className="skip" href="#content">
          Skip to content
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
