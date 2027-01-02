/** The same rules as look_problems in the API, which checks again before saving. */

import type { BrandColors } from "@/lib/api";

export const READABLE = 4.5;

function light(color: string): number {
  const [red = 0, green = 0, blue = 0] = [1, 3, 5].map((start) => {
    const part = parseInt(color.slice(start, start + 2), 16) / 255;
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

export function contrast(one: string, other: string): number {
  const [a, b] = [light(one), light(other)];
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

/** The color to write with on top of the accent color. */
export const onAccent = (colors: BrandColors): string =>
  contrast(colors.text, colors.accent) >= contrast(colors.background, colors.accent)
    ? colors.text
    : colors.background;

/** Whether white words on it would be hard to read. The server then uses a darker one. */
export const isLight = (color: string): boolean => light(color) > 1.05 / READABLE - 0.05;
