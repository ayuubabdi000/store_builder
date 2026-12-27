/** Decides whether the legal texts may be seen. Read on the server only. */

import { LEGAL_VERSION, privacy, terms, type LegalText } from "../texts/legal/index.ts";

type Settings = Record<string, string | undefined>;
export type Operator = { name: string; country: string; email: string };
/** `approved`: for everybody. `draft`: only where drafts are switched on, and marked. `waiting`: not shown. */
export type LegalState = "approved" | "draft" | "waiting";

export function readOperator(settings: Settings): Operator | null {
  const { OPERATOR_NAME: name, OPERATOR_COUNTRY: country, OPERATOR_EMAIL: email } = settings;
  return name && country && email ? { name, country, email } : null;
}

const all = [privacy.en, privacy.so, terms.en, terms.so];

/** A gap in brackets means that nobody can have approved the text. */
export const hasGaps = (texts: LegalText[] = all) => texts.some((one) => one.parts.some(([, text]) => /[[\]]/.test(text)));

export function legalState(settings: Settings, gaps = hasGaps()): LegalState {
  if (settings.TERMS_VERSION === LEGAL_VERSION && readOperator(settings) && !gaps) return "approved";
  return settings.LEGAL_DRAFTS === "show" ? "draft" : "waiting";
}
