import raw from "../../store.config.json";

export type StoreConfig = {
  schema_version: number;
  brand: {
    name: string;
    tagline: string;
    description: string;
    colors: { background: string; text: string; accent: string; accent_text: string };
    font: string;
  };
  home: { headline: string };
  footer: { text: string };
};

export const config: StoreConfig = raw;
