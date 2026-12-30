/** One of our own pictures in several widths, so that a small place does not load the full one. */
export const small = (file: string) => ({
  src: `${file}?w=800`,
  srcSet: [160, 400, 800].map((width) => `${file}?w=${width} ${width}w`).join(", "),
});

type Props = { own?: string; url: string | null | undefined; name: string };

/** A product’s picture as its owner sees it, or a plain tile where there is none. `own` is kept by us, and goes first. */
export function Photo({ own, url, name }: Props) {
  if (own)
    return (
      // Private, so Next.js cannot fetch it. Beside the name on a phone, and otherwise as wide as a card.
      // eslint-disable-next-line @next/next/no-img-element
      <img className="photo" {...small(own)} sizes="(max-width: 40rem) 5rem, 24rem" alt={name} loading="lazy" />
    );
  return url ? (
    // A supplier’s photo loads straight from the marketplace, which is not told which page asked.
    // eslint-disable-next-line @next/next/no-img-element
    <img className="photo" src={url} alt={name} loading="lazy" referrerPolicy="no-referrer" />
  ) : (
    <span className="photo none">No photo yet</span>
  );
}
