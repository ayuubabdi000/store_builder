"use client";

import { useEffect, useRef, useState } from "react";
import { Notice } from "@/components/Notice";
import { callApi, type ApiError } from "@/lib/api";

/** The private address of an order, for a shopper who lost it. */
export function ShopperLink({ path, number }: { path: string; number: number }) {
  const [address, setAddress] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (address) field.current?.select();
  }, [address]);

  async function show() {
    const result = await callApi<{ address: string }>("POST", `${path}/orders/${number}/link`);
    setError(result.ok ? null : result.error);
    if (result.ok) setAddress(result.data.address);
  }

  if (!address)
    return (
      <>
        {error && <Notice error={error} />}
        <div className="does"><button type="button" className="quiet" onClick={show}>The shopper lost their page</button></div>
      </>
    );
  return (
    <label>
      Address of this order’s page
      <input ref={field} readOnly value={address} />
      <span className="hint">Copy it, and send it only to this shopper.</span>
    </label>
  );
}
