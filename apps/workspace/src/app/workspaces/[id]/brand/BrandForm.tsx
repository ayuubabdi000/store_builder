"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { ApiError, Brand, BrandColors } from "@/lib/api";
import { contrast, READABLE } from "@/lib/colors";
import { useSide } from "@/components/StoreSide";

type Act = Promise<ApiError | null>;
type Props = {
  brand: Brand;
  productsPage: string;
  busy: boolean;
  onOpen: (open: boolean) => void;
  save: (body: unknown) => Act;
  approve: () => Act;
};

const colorNames: [keyof BrandColors, string, string][] = [
  ["background", "Page color", "Behind everything"],
  ["surface", "Card color", "Behind each product"],
  ["text", "Text color", "All writing"],
  ["primary", "Main color", "Buttons and links"],
  ["accent", "Highlight color", "Small labels"],
];
const pairs: [keyof BrandColors, keyof BrandColors, string][] = [
  ["text", "background", "Text on the page"],
  ["text", "surface", "Text on cards"],
  ["primary", "background", "Buttons and links on the page"],
  ["primary", "surface", "Links on cards"],
];
const list = (text: string) => text.split(",").map((part) => part.trim()).filter(Boolean);

export function BrandForm({ brand, productsPage, busy, onOpen, save, approve }: Props) {
  const form = useRef<HTMLFormElement>(null);
  const [text, setText] = useState({
    name: brand.name,
    tagline: brand.tagline,
    description: brand.description,
    tone: brand.voice.tone,
    use: brand.voice.use.join(", "),
    avoid: brand.voice.avoid.join(", "),
  });
  const [colors, setColors] = useState(brand.colors);
  const [font, setFont] = useState(brand.font);
  const [open, setOpen] = useState(false); // every detail, to change it
  const [changed, setChanged] = useState(false);
  const [problems, setProblems] = useState<Record<string, string>>({});

  useEffect(() => {
    onOpen(open);
    return () => onOpen(false);
  }, [open, onOpen]);
  useSide({ brand: { name: text.name, tagline: text.tagline, colors, font } });
  useEffect(() => {
    form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
  }, [problems]);

  function check(): Record<string, string> {
    const found: Record<string, string> = {};
    for (const key of ["name", "tagline", "description", "tone"] as const) {
      if (!text[key].trim()) found[key] = "This cannot be empty.";
    }
    for (const key of ["use", "avoid"] as const) {
      const words = list(text[key]);
      if (words.length > 8) found[key] = "Use at most 8.";
      if (words.some((word) => word.length > 200)) found[key] = "Shorten these.";
    }
    return found;
  }

  async function saveChanges(event: FormEvent) {
    event.preventDefault();
    const found = check();
    setProblems(found);
    if (Object.keys(found).length > 0) return;
    const { tone, use, avoid, ...words } = text;
    const failed = await save({
      revision: brand.revision,
      ...words,
      voice: { tone, use: list(use), avoid: list(avoid) },
      colors,
      font,
    });
    if (failed?.fields) {
      setProblems(
        Object.fromEntries(
          Object.entries(failed.fields).map(([key, problem]) => [
            key.replace("voice.", "").replace(/^(use|avoid)\..*/, "$1"),
            problem,
          ]),
        ),
      );
    } else if (!failed) setChanged(false); // saving without a real change keeps this version
  }

  /** What every field shares: its label, hint, and problem. */
  function field(key: string, label: string, hint: string, input: (shared: object) => React.ReactNode) {
    const id = `brand-${key.replace(".", "-")}`;
    const described = [hint && `${id}-hint`, problems[key] && `${id}-problem`].filter(Boolean);
    return (
      <div className="field" key={key}>
        <label htmlFor={id}>{label}</label>
        {hint && <p id={`${id}-hint`} className="hint">{hint}</p>}
        {input({
          id,
          "aria-invalid": Boolean(problems[key]),
          "aria-describedby": described.join(" ") || undefined,
        })}
        {problems[key] && <p id={`${id}-problem`} className="problem">{problems[key]}</p>}
      </div>
    );
  }

  const words = (key: keyof typeof text, label: string, max: number, hint = "", rows = 0) =>
    field(key, label, hint, (shared) => {
      const props = {
        ...shared,
        maxLength: max,
        value: text[key],
        onChange: (event: { target: { value: string } }) => {
          setChanged(true);
          setText({ ...text, [key]: event.target.value });
        },
      };
      return rows ? <textarea rows={rows} {...props} /> : <input autoComplete="off" {...props} />;
    });

  return (
    <>
      <div role="status">
        {brand.approved && !changed && (
          <p className="success">
            <strong>Your brand is approved.</strong> Next,{" "}
            <Link href={productsPage}>review your products</Link>.
          </p>
        )}
      </div>
      {!open && (
        <section className="answer" aria-labelledby="brand-short">
          <h2 id="brand-short">{brand.name}</h2>
          <p><strong>{brand.tagline}</strong></p>
          <p>{brand.description}</p>
          <ul className="paints" aria-label="Your colors">
            {colorNames.map(([key, label]) => <li key={key} style={{ background: brand.colors[key] }}><span className="hidden-label">{label}: {brand.colors[key]}</span></li>)}
          </ul>
          <div className="actions">
            {!brand.approved && (
              <button type="button" disabled={busy} onClick={() => void approve()}>{busy ? "Approving…" : "Approve this brand"}</button>
            )}
            <button type="button" className="quiet" onClick={() => setOpen(true)}>Change the details</button>
          </div>
          {!brand.approved && brand.earlier_approved && <p className="hint">This is not approved yet. Your earlier brand still is.</p>}
        </section>
      )}
      {open && <form ref={form} onSubmit={saveChanges} noValidate>
        <section className="card">
          <h2>Name and words</h2>
          {words("name", "Store name", 80)}
          {words("tagline", "Tagline", 160)}
          {words("description", "Short description", 1000, "", 4)}
          <p className="hint">{brand.reason}</p>
        </section>

        <section className="card">
          <h2>How your store speaks</h2>
          {words("tone", "Tone of voice", 200)}
          {words("use", "Words to use", 1700, "Separate them with commas.")}
          {words("avoid", "Words to avoid", 1700, "Separate them with commas.")}
        </section>

        <section className="card">
          <h2>Colors and font</h2>
          <div className="swatches">
            {colorNames.map(([key, label, hint]) =>
              field(`colors.${key}`, label, hint, (shared) => (
                <input
                  type="color"
                  {...shared}
                  value={colors[key]}
                  onChange={(event) => {
                    setChanged(true);
                    setColors({ ...colors, [key]: event.target.value });
                  }}
                />
              )),
            )}
          </div>
          <ul className="readable" aria-label="Can people read it?">
            {pairs.map(([front, behind, label]) => {
              const good = contrast(colors[front], colors[behind]) >= READABLE;
              return (
                <li key={label} data-good={good}>
                  {label}: <strong>{good ? "Easy to read" : "Hard to read"}</strong>
                </li>
              );
            })}
          </ul>
          {field("font", "Font", "", (shared) => (
            <select
              {...shared}
              value={font}
              onChange={(event) => {
                setChanged(true);
                setFont(event.target.value);
              }}
            >
              {brand.fonts.map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          ))}
        </section>

        <div className="finish end stays">
          {changed ? (
            <>
              <button type="submit" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
              <p className="hint">
                {brand.approved
                  ? "A changed brand must be approved again."
                  : "Save your changes before you approve."}
              </p>
            </>
          ) : (
            <button type="button" className="quiet" onClick={() => setOpen(false)}>Close the details</button>
          )}
        </div>
      </form>}
    </>
  );
}
