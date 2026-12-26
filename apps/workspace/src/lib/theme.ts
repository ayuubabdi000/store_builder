/** Light or dark. Until somebody chooses, their device decides. */

export type Theme = "light" | "dark";

export const THEME_COOKIE = "theme";
const ONE_YEAR = 31_536_000;
const NEWS = "theme-news";
const DARK = "(prefers-color-scheme: dark)";

export const readTheme = (value: string | undefined): Theme | undefined =>
  value === "light" || value === "dark" ? value : undefined;

/** What this browser shows now. */
export const shownTheme = (): Theme =>
  readTheme(document.documentElement.dataset.theme) ?? (window.matchMedia(DARK).matches ? "dark" : "light");

/** Changes the page at once. The cookie lets the server send the right colors next time, so nothing flashes. */
export function chooseTheme(theme: Theme) {
  const safe = window.location.protocol === "https:" ? "; secure" : "";
  document.cookie = `${THEME_COOKIE}=${theme}; path=/; max-age=${ONE_YEAR}; samesite=lax${safe}`;
  document.documentElement.dataset.theme = theme;
  window.dispatchEvent(new Event(NEWS));
}

export function onTheme(listener: () => void) {
  const device = window.matchMedia(DARK);
  window.addEventListener(NEWS, listener);
  device.addEventListener("change", listener);
  return () => {
    window.removeEventListener(NEWS, listener);
    device.removeEventListener("change", listener);
  };
}
