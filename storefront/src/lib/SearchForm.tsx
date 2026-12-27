/** The search field. It is here, and not with the components, so that every design has it. */

import { MOST_LETTERS } from "./search";
import { t } from "./text";

/** A plain form, so it works before any script has loaded. */
export function SearchForm({ words = "" }: { words?: string }) {
  return (
    <form className="search" action="/search" role="search">
      <label className="field">
        <span className="hidden">{t.searchFor}</span>
        <input name="q" type="search" maxLength={MOST_LETTERS} defaultValue={words} placeholder={t.searchFor} required />
      </label>
      <button type="submit" className="button">
        {t.search}
      </button>
    </form>
  );
}
