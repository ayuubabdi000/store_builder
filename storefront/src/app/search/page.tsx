import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { readWords, searchAddress } from "@/lib/search";
import { SearchForm } from "@/lib/SearchForm";
import { t } from "@/lib/text";

export const metadata: Metadata = { title: t.search };

/** The form sends the words behind a question mark. They move into the path, so that filters can follow them. */
export default async function SearchPage({ searchParams }: PageProps<"/search">) {
  const { q } = await searchParams;
  const words = readWords(encodeURIComponent((Array.isArray(q) ? q[0] : q) ?? ""));
  if (words) redirect(searchAddress(words));
  return (
    <div className="wide section">
      <h1>{t.search}</h1>
      <SearchForm />
    </div>
  );
}
