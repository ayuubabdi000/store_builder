/** The words of this store's language. Use these instead of writing a word into a page. */

import { config } from "./config";
import { WORDS, type StoreLanguage } from "./words";

export const language: StoreLanguage = config.language === "so" ? "so" : "en";
export const t = WORDS[language];
