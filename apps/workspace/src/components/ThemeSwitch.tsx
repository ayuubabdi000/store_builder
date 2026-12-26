"use client";

import { useSyncExternalStore } from "react";
import { Icon } from "@/components/Icon";
import { chooseTheme, onTheme, shownTheme } from "@/lib/theme";

const CHOICES = [
  { theme: "light", name: "Light", icon: "sun" },
  { theme: "dark", name: "Dark", icon: "moon" },
] as const;

export function ThemeSwitch() {
  // The server does not know the device, so neither is marked until the page runs.
  const shown = useSyncExternalStore(onTheme, shownTheme, () => null);
  return (
    <div className="switch" role="group" aria-label="Appearance">
      {CHOICES.map(({ theme, name, icon }) => (
        <button
          key={theme}
          type="button"
          aria-label={name}
          title={name}
          aria-pressed={shown === theme}
          onClick={() => chooseTheme(theme)}
        >
          <Icon name={icon} />
        </button>
      ))}
    </div>
  );
}
