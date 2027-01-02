import type { Metadata, Viewport } from "next";
import { DM_Sans, Source_Serif_4 } from "next/font/google";
import { cookies } from "next/headers";
import type { ReactNode } from "react";
import { LegalLinks } from "@/components/LegalLinks";
import { readTheme, THEME_COOKIE } from "@/lib/theme";
import "./tokens.css";
import "./globals.css";

// Downloaded once during the build, and then served from this site.
const display = Source_Serif_4({ subsets: ["latin"], variable: "--font-display" });
const text = DM_Sans({ subsets: ["latin"], variable: "--font-text" });

export const metadata: Metadata = {
  title: { default: "Upstoro", template: "%s · Upstoro" },
  description: "Turn a business idea into an online store.",
};

// Known before the styles arrive, so that a dark device never shows a white page first.
export const viewport: Viewport = { colorScheme: "light dark" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const theme = readTheme((await cookies()).get(THEME_COOKIE)?.value);
  return (
    <html lang="en" className={`${display.variable} ${text.variable}`} data-theme={theme}>
      <body>
        {process.env.TEST_COPY === "on" && (
          <p className="test-copy">
            <meta name="robots" content="noindex" />
            <strong>This is the test copy.</strong> Everything here is invented, and may be deleted at any time.
          </p>
        )}
        {children}
        <LegalLinks />
      </body>
    </html>
  );
}
