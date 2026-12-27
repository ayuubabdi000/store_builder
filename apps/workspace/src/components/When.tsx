"use client";

import { useSyncExternalStore } from "react";

const never = () => () => {};
const words = (at: string, timeZone?: string) =>
  new Date(at).toLocaleString("en", { dateStyle: "medium", timeStyle: "short", timeZone });

/** A time where the owner is. The server does not know where, so the first answer has the world's time. */
export function When({ at }: { at: string }) {
  const text = useSyncExternalStore(never, () => words(at), () => words(at, "UTC"));
  return <time dateTime={at}>{text}</time>;
}
