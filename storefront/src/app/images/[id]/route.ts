/** Passes on this store's kept pictures, so that a browser only ever contacts the store itself. */

import { storeAddress } from "@/lib/commerce";

export async function GET(_: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f-]{36}$/.test(id)) return new Response(null, { status: 404 });
  const signal = AbortSignal.timeout(10_000);
  const picture = await fetch(`${storeAddress()}/images/${id}`, { cache: "no-store", signal });
  const type = picture.headers.get("content-type") ?? "";
  if (!picture.ok || !/^image\/(jpeg|png|webp)$/.test(type))
    return new Response(null, { status: picture.ok ? 502 : picture.status });
  const headers = { "Content-Type": type, "Cache-Control": "public, max-age=300" };
  return new Response(picture.body, { headers });
}
