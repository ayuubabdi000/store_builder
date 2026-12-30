import type { Metadata } from "next";
import Link from "next/link";
import { requireUser } from "@/lib/session";
import { TableWork } from "./TableWork";

export const metadata: Metadata = { title: "Products from a table" };

export default async function TablePage({ params }: { params: Promise<{ id: string }> }) {
  await requireUser();
  const path = `/workspaces/${encodeURIComponent((await params).id)}`;
  return (
    <main className="page products-page slim">
      <Link className="back" href={`${path}/products`}>All products</Link>
      <h1>Products from a table</h1>
      <p>Bring in up to 100 products at once. You see everything before anything is saved, and shoppers see new products only after your yes.</p>
      <section className="card" aria-labelledby="how">
        <h2 id="how">How your table must look</h2>
        <ol>
          <li>Download the example, and open it with your table program, such as Excel or Google Sheets.</li>
          <li>Write your products into it. Only “name” and “price” are needed. A product in several sizes gets one row for each size, with the same number.</li>
          <li>Save it as <strong>CSV</strong>, and choose that file below.</li>
        </ol>
        <div className="actions">
          <a className="pill light" href={`/api/v1${path}/products/table?example=true`} download>Download the example</a>
          <a className="pill light" href={`/api/v1${path}/products/table`} download>Download my products</a>
        </div>
      </section>
      <TableWork path={path} />
    </main>
  );
}
