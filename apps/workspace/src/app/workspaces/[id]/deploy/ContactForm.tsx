"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError, type StoreContact } from "@/lib/api";
import { date } from "@/lib/texts";

type Props = { path: string; first: StoreContact };
type Fields = Partial<Record<"name" | "email" | "phone", string>>;

/** Who is behind the store. Shoppers see it, and nobody can publish without it. */
export function ContactForm({ path, first }: Props) {
  const router = useRouter();
  const [open, setOpen] = useState(first.contact === null && (first.automatic === null || first.due !== null));
  const [fields, setFields] = useState<Fields>({});
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const { contact, automatic, due, suggested } = first;
  const shown = contact ?? automatic;

  // Whoever was sent here to add a phone number finds the form open.
  useEffect(() => {
    if (window.location.hash === "#contact") setOpen(true);
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const body = {
      name: String(data.get("name")),
      email: String(data.get("email")).trim(),
      phone: String(data.get("phone")),
      whatsapp: data.get("whatsapp") === "on",
    };
    setBusy(true);
    setError(null);
    setFields({});
    const result = await callApi<StoreContact>("PUT", `${path}/contact`, body);
    setBusy(false);
    if (result.ok) {
      setOpen(false);
      router.refresh();
      return;
    }
    const wrong = result.error.fields;
    if (!wrong) return setError(result.error);
    setFields({
      name: wrong.name && "Use between 2 and 80 letters.",
      email: wrong.email && "Enter an email address, like name@example.com.",
      phone: wrong.phone && "Begin with + and the number of your country, like +252 61 2345678.",
    });
    const field = form.elements.namedItem(Object.keys(wrong)[0]!);
    if (field instanceof HTMLInputElement) field.focus();
  }

  const field = (name: keyof Fields, label: string, type: string, value: string, hint?: string) => (
    <>
      <label htmlFor={`contact-${name}`}>{label}</label>
      <input
        id={`contact-${name}`}
        name={name}
        type={type}
        defaultValue={value}
        maxLength={name === "name" ? 80 : name === "email" ? 254 : 40}
        autoComplete={name === "phone" ? "tel" : name}
        required={name !== "phone"}
        aria-invalid={Boolean(fields[name])}
        aria-describedby={fields[name] || hint ? `contact-${name}-hint` : undefined}
      />
      {(fields[name] || hint) && (
        <p id={`contact-${name}-hint`} className={fields[name] ? "problem" : "hint"}>{fields[name] || hint}</p>
      )}
    </>
  );

  return (
    <section className="card" aria-labelledby="contact">
      <h2 id="contact">Who is behind this store</h2>
      {due && !contact && (
        <p className="notice">
          <strong>Please fill this in before {date(due)}.</strong> After that, your store goes offline until you do.
        </p>
      )}
      {open ? (
        <>
          <p>Shoppers see this on your store&apos;s contact page. You need it before you can publish.</p>
          {!contact && <p className="hint">We filled in what you told us already. Change what is wrong.</p>}
          <form className="confirm" method="post" onSubmit={save} noValidate>
            {error && <Notice error={error} />}
            {field("name", "Your name, or the name of your business", "text", contact?.name ?? suggested.name)}
            {field("email", "Email for shoppers", "email", contact?.email ?? suggested.email)}
            {field("phone", "Phone (only if you want)", "tel", contact?.phone ?? suggested.phone, "With the number of your country, like +252 61 2345678.")}
            <div className="check">
              <input id="contact-whatsapp" name="whatsapp" type="checkbox" defaultChecked={contact?.whatsapp ?? false} />
              <label htmlFor="contact-whatsapp">Shoppers can write to this number with WhatsApp</label>
            </div>
            <p className="hint">
              If you agree on a sale with a shopper, it is between the two of you. Store Builder takes no part in it.
            </p>
            <div className="actions">
              <button type="submit" disabled={busy}>{busy ? "One moment…" : "Save contact"}</button>
              {shown && <button type="button" className="quiet" onClick={() => setOpen(false)}>Cancel</button>}
            </div>
          </form>
        </>
      ) : (
        shown && (
          <>
            {!contact && <p>Shoppers will see this on your store&apos;s contact page once you publish:</p>}
            <p className="address">
              <strong>{shown.name}</strong>, {shown.email}
              {shown.phone && `, ${shown.phone}`}
              {shown.whatsapp && " (WhatsApp)"}
            </p>
            <div className="actions">
              <button type="button" className="quiet" onClick={() => setOpen(true)}>Change contact…</button>
            </div>
          </>
        )
      )}
    </section>
  );
}
