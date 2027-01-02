import type { Texts } from "@/lib/language";

/** What Shared, Reserved, and Own store server mean. It promises no number (015, FR-1419). */
export function PowerKinds({ words }: { words: Texts["plan"]["power"] }) {
  return (
    <details>
      <summary>{words.kindsTitle}</summary>
      <ul>{words.kinds.map((one) => <li key={one}>{one}</li>)}</ul>
    </details>
  );
}
