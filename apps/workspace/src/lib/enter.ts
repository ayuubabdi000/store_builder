import type { KeyboardEvent } from "react";

/** Enter sends, as in a chat. On a phone it makes a new line, because there is no Shift key to hold. */
export function enterSends(event: KeyboardEvent<HTMLTextAreaElement>, ready: boolean) {
  if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
  if (!matchMedia("(hover: hover) and (pointer: fine)").matches) return;
  event.preventDefault();
  if (ready) event.currentTarget.form?.requestSubmit();
}
