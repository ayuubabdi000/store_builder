import type { Metadata } from "next";
import { Instrument_Sans } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

// Downloaded once during the build, and then served from this site.
const font = Instrument_Sans({ subsets: ["latin"], variable: "--font" });

export const metadata: Metadata = {
  title: { default: "Store Builder", template: "%s · Store Builder" },
  description: "Turn a business idea into an online store.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={font.variable}>
      <body>{children}</body>
    </html>
  );
}
