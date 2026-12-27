import type { Account } from "@/lib/api";
import { dayIn, fill, textsFor, type Language } from "@/lib/language";

const ORDER = ["stores", "online", "ai", "searches", "pictures"] as const;

/** What an owner used, before it runs out. */
export function Use({ use, language }: { use: Account["use"]; language: Language }) {
  const t = textsFor(language).use;
  const shown = ORDER.filter((name) => use[name]);
  if (shown.length === 0) return null;
  const again = shown.map((name) => use[name]!.resets_at).find(Boolean);
  return (
    <section className="card" aria-labelledby="use">
      <h2 id="use">{t.title}</h2>
      <ul className="use">
        {shown.map((name) => {
          const { used, limit } = use[name]!;
          return (
            <li key={name}>
              <label htmlFor={`use-${name}`}>{t.names[name]}</label>
              <span>{fill(t.of, { used: String(used), limit: String(limit) })}</span>
              <progress id={`use-${name}`} max={Math.max(limit, 1)} value={Math.min(used, limit)} data-near={used >= limit * 0.8} />
            </li>
          );
        })}
      </ul>
      {again && <p className="hint">{fill(t.again, { date: dayIn(language, again) })}</p>}
    </section>
  );
}
