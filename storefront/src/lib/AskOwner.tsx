/** Leads to the owner. Store Builder knows how they can be reached, and the store does not. */

import { t } from "./text";

export function AskOwner({ slug }: { slug: string }) {
  return (
    <a className="ask" href={`/-/ask?product=${encodeURIComponent(slug)}`} rel="nofollow">
      {t.ask}
    </a>
  );
}
