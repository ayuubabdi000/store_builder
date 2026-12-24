/** A supplier's photo, shown to the owner only, or a plain tile where there is none. */
export function Photo({ url, name }: { url: string | null | undefined; name: string }) {
  return url ? (
    // Loaded straight from the marketplace. It is not told which page asked for it.
    // eslint-disable-next-line @next/next/no-img-element
    <img className="photo" src={url} alt={name} loading="lazy" referrerPolicy="no-referrer" />
  ) : (
    <span className="photo none">No photo yet</span>
  );
}
