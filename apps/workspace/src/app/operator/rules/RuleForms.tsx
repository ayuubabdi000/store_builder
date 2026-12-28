"use client";

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type InBoth } from "@/lib/api";

export type Rule = {
  id: string;
  name: InBoth;
  text: InBoth;
  clear: string[];
  unclear: string[];
  harmless: string[];
  on: boolean;
  revision: number;
};

const WORDS = [
  ["clear", "Clear words", "They refuse at once. Whole words or short phrases, with commas between them."],
  ["unclear", "Unclear words", "You decide each time."],
  ["harmless", "Harmless phrases", "They are never found, such as “water pistol”."],
] as const;

/** Changes one rule, or writes a new one. */
export function RuleForm({ rule }: { rule?: Rule }) {
  const router = useRouter();
  const id = useId();
  const [error, setError] = useState<ApiError | null>(null);
  const [state, setState] = useState<"" | "busy" | "saved">("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const words = (name: string) => text(name).split(/[,\n]/).map((one) => one.trim()).filter(Boolean);
    const body = {
      name: { en: text("name-en"), so: text("name-so") },
      text: { en: text("text-en"), so: text("text-so") },
      clear: words("clear"),
      unclear: words("unclear"),
      harmless: words("harmless"),
      on: data.get("on") === "on",
      ...(rule && { revision: rule.revision }),
    };
    setState("busy");
    const result = await callApi(rule ? "PUT" : "POST", `/operator/rules${rule ? `/${rule.id}` : ""}`, body);
    setError(result.ok ? null : result.error);
    setState(result.ok ? "saved" : "");
    if (!result.ok) return;
    if (!rule) form.reset();
    router.refresh();
  }

  const line = (name: "name" | "text", language: "en" | "so", label: string) => (
    <div>
      <label htmlFor={`${id}-${name}-${language}`}>{label}</label>
      {name === "name" ? (
        <input id={`${id}-${name}-${language}`} name={`${name}-${language}`} defaultValue={rule?.name[language]} required maxLength={120} lang={language} autoComplete="off" />
      ) : (
        <textarea id={`${id}-${name}-${language}`} name={`${name}-${language}`} defaultValue={rule?.text[language]} required maxLength={500} rows={2} lang={language} />
      )}
    </div>
  );

  return (
    <form className="confirm" onSubmit={save}>
      {error && <Notice error={error} />}
      {line("name", "en", "Name in English")}
      {line("name", "so", "Name in Somali")}
      {line("text", "en", "Explanation in English")}
      {line("text", "so", "Explanation in Somali")}
      {WORDS.map(([name, label, hint]) => (
        <div key={name}>
          <label htmlFor={`${id}-${name}`}>{label}</label>
          <textarea id={`${id}-${name}`} name={name} rows={3} defaultValue={rule?.[name].join(", ")} aria-describedby={`${id}-${name}-hint`} />
          <p id={`${id}-${name}-hint`} className="hint">{hint}</p>
        </div>
      ))}
      <label className="check"><input type="checkbox" name="on" defaultChecked={rule?.on ?? true} /> This rule is in force</label>
      <div className="actions">
        <button type="submit" disabled={state === "busy"}>{state === "busy" ? "One moment…" : rule ? "Save" : "Add this rule"}</button>
      </div>
      <p role="status" className="hint">{state === "saved" && "Saved. Stores that are online are looked at within a minute."}</p>
    </form>
  );
}

/** Shows what the rules would say about a text. */
export function TryRules() {
  const id = useId();
  const [error, setError] = useState<ApiError | null>(null);
  const [finds, setFinds] = useState<{ rule: string; clear: boolean; found: string }[] | null>(null);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = String(new FormData(event.currentTarget).get("text"));
    const result = await callApi<typeof finds>("POST", "/operator/rules/try", { text });
    setError(result.ok ? null : result.error);
    setFinds(result.ok ? result.data : null);
  }

  return (
    <form className="confirm" onSubmit={ask}>
      {error && <Notice error={error} />}
      <label htmlFor={id}>A text, such as a description</label>
      <textarea id={id} name="text" rows={3} maxLength={2000} required />
      <div className="actions"><button type="submit" className="quiet">Try it</button></div>
      <div role="status">
        {finds?.length === 0 && <p>No rule finds anything.</p>}
        {finds && finds.length > 0 && (
          <ul className="plain-list">
            {finds.map((one) => (
              <li key={one.rule}><strong>{one.rule}: {one.clear ? "refused" : "you decide"}</strong><span>“{one.found}”</span></li>
            ))}
          </ul>
        )}
      </div>
    </form>
  );
}
