/** The operator of the test server, and the codes that their app would show (RFC 6238). */

import { createHmac } from "node:crypto";

/** The public example of the standard, not a real one. */
const EXAMPLE = "GEZDGNBVGY3TQOJQ";

export const OPERATOR = { email: "a.very.long.name.for.an.address.of.the.operator@example.com", secret: EXAMPLE.repeat(2) };

const KEY = Buffer.from("12345678901234567890"); // the same secret, before it was written as letters

export function codeNow(): string {
  const step = Buffer.alloc(8);
  step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const digest = createHmac("sha1", KEY).update(step).digest();
  const start = digest.at(-1)! & 15;
  return String((digest.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}
