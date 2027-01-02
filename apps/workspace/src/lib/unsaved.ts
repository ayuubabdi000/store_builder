/** What was typed and chosen, until the server has it. It survives a reload. */

import type { Brief, BriefContent, OwnBusiness } from "@/lib/api";

/** In this browser tab only, unless `storage` says something else. */
function kept<T>(key: string, storage = () => sessionStorage) {
  return {
    read(): T | null {
      try {
        return JSON.parse(storage().getItem(key) ?? "null") as T | null;
      } catch {
        return null;
      }
    },
    write(value: T | null) {
      try {
        if (value === null) storage().removeItem(key);
        else storage().setItem(key, JSON.stringify(value));
      } catch {
        // Storage can be turned off. Normal saving still works.
      }
    },
  };
}

export const ideaBeforeSignIn = kept<string>("idea");
/** Only this one word, and in all tabs: the link that finishes signing up opens a new one. */
export const wayBeforeSignIn = kept<"own">("way", () => localStorage);

/** The name of the shop of somebody who sells already. */
export const shopBeforeSignIn = kept<string>("shop");

export const unsavedBrief = {
  read: (path: string) => kept<Partial<BriefContent>>(`unsaved:${path}`).read(),
  write: (path: string, content: Partial<BriefContent> | null) =>
    kept<Partial<BriefContent>>(`unsaved:${path}`).write(content),
};

export const unsavedBusiness = {
  read: (path: string) => kept<Partial<OwnBusiness>>(`business:${path}`).read(),
  write: (path: string, said: Partial<OwnBusiness> | null) => kept<Partial<OwnBusiness>>(`business:${path}`).write(said),
};

/** The newest copy that the server has confirmed. A page can be older, if it was prepared just before the save. */
export const savedBrief = {
  read: (path: string) => kept<Brief>(`saved:${path}`).read(),
  write: (path: string, brief: Brief) => kept<Brief>(`saved:${path}`).write(brief),
};
