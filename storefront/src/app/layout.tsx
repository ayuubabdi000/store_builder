import type { Metadata } from "next";
import type { CSSProperties, ReactNode } from "react";
import { config } from "@/lib/config";
import "@/styles/globals.css";

const { brand, footer } = config;

export const metadata: Metadata = { title: brand.name, description: brand.description };

const colors = {
  "--background": brand.colors.background,
  "--text": brand.colors.text,
  "--accent": brand.colors.accent,
  "--accent-text": brand.colors.accent_text,
} as CSSProperties;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" style={colors}>
      <body>
        <header>
          <strong>{brand.name}</strong>
        </header>
        <main>{children}</main>
        <footer>{footer.text}</footer>
      </body>
    </html>
  );
}
