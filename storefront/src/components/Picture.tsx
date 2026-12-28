import type { Product } from "@/lib/catalog";

/** The widths in which Store Builder keeps every picture. A preview has only the full size, and ignores the wish. */
const inWidths = (address: string, widths: number[]) => widths.map((one) => `${address}?w=${one} ${one}w`).join(", ");

/** How wide a product's picture is shown, so that the browser asks for no more than it needs. */
const PLACES = {
  tiny: "6rem", // in the cart, and to choose from
  card: "(min-width: 56rem) 18rem, 50vw",
  main: "(min-width: 56rem) 34rem, 100vw",
};

/** A product's picture. The empty text is for places where its name is already beside it. */
export function ProductPicture({ product, named = false, later = false, place = "main", first = false }: {
  product: Pick<Product, "image">;
  named?: boolean;
  later?: boolean; // loaded only when it is about to be seen
  place?: keyof typeof PLACES | "full"; // the full size is for looking closely
  first?: boolean; // what people came for, so it goes before everything else
}) {
  const { kind, ref, alt } = product.image;
  const isPhoto = kind === "image";
  const address = isPhoto ? `/images/${ref}` : `/products/${ref}.svg`;
  const sized = isPhoto && place !== "full" ? { srcSet: inWidths(address, [160, 400, 800]), sizes: PLACES[place] } : {};
  return (
    <img
      className="picture"
      {...sized}
      src={isPhoto && place === "full" ? `${address}?w=full` : address}
      alt={named ? "" : alt}
      width={800}
      height={800}
      loading={later ? "lazy" : undefined}
      fetchPriority={first ? "high" : undefined}
    />
  );
}

/** A big picture of the store itself, across the whole page. */
export function StorePicture({ image }: { image: { id: string; alt: string } }) {
  const address = `/images/${image.id}`;
  return <img src={address} srcSet={inWidths(address, [400, 800, 1200])} sizes="(min-width: 75rem) 72rem, 100vw" alt={image.alt} />;
}
