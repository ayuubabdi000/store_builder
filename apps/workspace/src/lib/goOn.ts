/** Remembers in this tab that somebody wanted to begin, and needs a plan first. After paying, it goes on by itself. */

const KEY = "begin-after-paying";

export function remember(workspace: string) {
  try {
    sessionStorage.setItem(KEY, workspace);
  } catch {
    // Without it, they press the button once more.
  }
}

/** Whether this was what they wanted. Only once, so that nothing begins a second time. */
export function wanted(workspace: string): boolean {
  try {
    if (sessionStorage.getItem(KEY) !== workspace) return false;
    sessionStorage.removeItem(KEY);
    return true;
  } catch {
    return false;
  }
}
