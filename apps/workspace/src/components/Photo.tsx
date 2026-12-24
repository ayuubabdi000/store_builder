/** A product’s picture as its owner sees it, or a plain tile where there is none. */
export function Photo({ url, name }: { url: string | null | undefined; name: string }) {
  return url ? (
    // A supplier’s photo loads straight from the marketplace, which is not told which page asked.
    // eslint-disable-next-line @next/next/no-img-element
    <img className="photo" src={url} alt={name} loading="lazy" referrerPolicy="no-referrer" />
  ) : (
    <span className="photo none">No photo yet</span>
  );
}
