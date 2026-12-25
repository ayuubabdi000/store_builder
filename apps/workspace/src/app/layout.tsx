import type { Metadata } from "next";
import { Geist, Inter } from "next/font/google";
import type { ReactNode } from "react";
import "./tokens.css";
import "./globals.css";

// Downloaded once during the build, and then served from this site.
const display = Geist({ subsets: ["latin"], variable: "--font-display" });
const text = Inter({ subsets: ["latin"], variable: "--font-text" });

export const metadata: Metadata = {
  title: { default: "Store Builder", template: "%s · Store Builder" },
  description: "Turn a business idea into an online store.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${text.variable}`}>
      <body>{children}</body>
    </html>
  );
}
