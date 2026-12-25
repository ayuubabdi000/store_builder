/** Turns the brand's colors and font into values that the styles use. */

import type { CSSProperties } from "react";
import type { Colors } from "./config";

const FAMILIES: Record<string, string> = {
  Inter: '"Inter Variable", sans-serif',
  "DM Sans": '"DM Sans Variable", sans-serif',
  Nunito: '"Nunito Variable", sans-serif',
  Poppins: '"Poppins", sans-serif',
  "Space Grotesk": '"Space Grotesk Variable", sans-serif',
  Lora: '"Lora Variable", serif',
  "Playfair Display": '"Playfair Display Variable", serif',
  "Source Serif 4": '"Source Serif 4 Variable", serif',
};

export const family = (font: string): string => FAMILIES[font] ?? "sans-serif";

function brightness(color: string): number {
  const parts = [1, 3, 5].map((start) => {
    const part = parseInt(color.slice(start, start + 2), 16) / 255;
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * (parts[0] ?? 0) + 0.7152 * (parts[1] ?? 0) + 0.0722 * (parts[2] ?? 0);
}

export function contrast(one: string, two: string): number {
  const [a, b] = [brightness(one), brightness(two)];
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

/** The brand color that is easiest to read on another one. */
export function readableOn(behind: string, colors: Colors): string {
  const { text, background } = colors;
  return contrast(text, behind) > contrast(background, behind) ? text : background;
}

/** The small picture on a browser tab: the store's first letter on its main color. */
export function tabIcon(name: string, colors: Colors): string {
  const letter = (/[\p{L}\p{N}]/u.exec(name)?.[0] ?? "").toUpperCase();
  const drawing = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="${colors.primary}"/><text x="16" y="23" font-family="sans-serif" font-size="20" font-weight="600" text-anchor="middle" fill="${readableOn(colors.primary, colors)}">${letter}</text></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(drawing)}`;
}

export function theme(colors: Colors, font: string): CSSProperties {
  return {
    "--background": colors.background,
    "--surface": colors.surface,
    "--text": colors.text,
    "--primary": colors.primary,
    "--on-primary": readableOn(colors.primary, colors),
    "--accent": colors.accent,
    "--on-accent": readableOn(colors.accent, colors),
    "--font": family(font),
  } as CSSProperties;
}
