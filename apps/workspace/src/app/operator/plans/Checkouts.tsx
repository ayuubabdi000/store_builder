import Link from "next/link";
import { priced } from "@/lib/money";
import { day } from "@/lib/texts";
import { OperatorForm } from "../OperatorForm";

export type Checkout = {
  id: string;
  buys: "plan" | "credits";
  account_id: string;
  email: string | null;
  name: string;
  price_minor: number;
  currency: string;
  chain: string;
  token: string;
  is_test: boolean;
  state: "new" | "open" | "seen" | "short" | "ended" | "unclear" | "failed" | "refused" | "paid";
  due: string | null;
  received: string | null;
  tx: string | null;
  why: string | null;
  created_at: string;
  payment_id: string | null;
};

const STATES: Record<Checkout["state"], string> = {
  new: "the page is being made",
  open: "nothing has arrived yet",
  seen: "seen, and not confirmed yet",
  short: "too little has arrived",
  ended: "ended, and nothing arrived",
  unclear: "needs you",
  failed: "the page could not be made",
  refused: "you said no",
  paid: "paid",
};
const WHY: Record<string, string> = {
  late: "The money arrived after the time was over.",
  less: "Less arrived than was agreed.",
  rest_missing: "The missing rest did not arrive within a day.",
  gone: "ChainPayments does not know this payment any more.",
  other_payment: "The number of the payment is not ours.",
  other_kind: "It is a test payment, or the other way round.",
  other_coin: "Another coin or network was used.",
  other_amount: "ChainPayments names another amount than was agreed.",
  unknown_state: "ChainPayments sent a word that we do not know.",
};
const UNDECIDED = ["unclear", "short", "ended"];

/** Payments through ChainPayments. Those that fit give what was bought by themselves, and only the others need somebody. */
export function Checkouts({ found }: { found: Checkout[] }) {
  if (found.length === 0) return null;
  const decide = (one: Checkout) => (
    <>
      <p>Look into your own wallet first. {one.tx && <span className="address">The number on the network is {one.tx}.</span>}</p>
      <OperatorForm
        path={`/checkouts/${one.id}`}
        fields={[
          { name: "decision", label: "Decision", options: one.buys === "plan" ? [["refused", "No, the plan does not begin"], ["paid", "Yes, begin the plan"]] : [["refused", "No, the credits do not arrive"], ["paid", "Yes, give the credits"]] },
          { name: "why", label: "Why? (the owner reads it if you say no)", type: "long", least: 3 },
        ]}
        button="Decide"
      />
    </>
  );
  return (
    <section className="card" aria-labelledby="checkouts">
      <h2 id="checkouts">Payments through ChainPayments</h2>
      <ul className="plain-list">
        {found.map((one) => (
          <li key={one.id}>
            <strong>{priced(one.price_minor, one.currency)} for “{one.name}”: {STATES[one.state]}{one.is_test && " (test)"}</strong>
            <span><Link href={`/operator/accounts/${one.account_id}`} prefetch={false}>{one.email ?? "A deleted account"}</Link>, {day(one.created_at)}</span>
            {one.due && <span>Agreed: {one.due} {one.token.toUpperCase()} on {one.chain}. Arrived: {one.received ?? "nothing"}.</span>}
            {one.why && <span className="address">{WHY[one.why] ?? one.why}</span>}
            {one.state === "unclear" && decide(one)}
            {one.state !== "unclear" && UNDECIDED.includes(one.state) && <details><summary>Decide it anyway</summary>{decide(one)}</details>}
          </li>
        ))}
      </ul>
    </section>
  );
}
