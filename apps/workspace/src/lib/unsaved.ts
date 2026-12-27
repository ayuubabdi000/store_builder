/** Text kept in this browser tab until the server has it. It survives a reload. */

import type { Brief, BriefContent } from "@/lib/api";

function kept<T>(key: string) {
  return {
    read(): T | null {
      try {
        return JSON.parse(sessionStorage.getItem(key) ?? "null") as T | null;
      } catch {
        return null;
      }
    },
    write(value: T | null) {
      try {
        if (value === null) sessionStorage.removeItem(key);
        else sessionStorage.setItem(key, JSON.stringify(value));
      } catch {
        // Storage can be turned off. Normal saving still works.
      }
    },
  };
}

export const ideaBeforeSignIn = kept<string>("idea");

export const unsavedBrief = {
  read: (path: string) => kept<Partial<BriefContent>>(`unsaved:${path}`).read(),
  write: (path: string, content: Partial<BriefContent> | null) =>
    kept<Partial<BriefContent>>(`unsaved:${path}`).write(content),
};

/** The newest copy that the server has confirmed. A page can be older, if it was prepared just before the save. */
export const savedBrief = {
  read: (path: string) => kept<Brief>(`saved:${path}`).read(),
  write: (path: string, brief: Brief) => kept<Brief>(`saved:${path}`).write(brief),
};
