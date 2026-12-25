import type { Product } from "@/lib/catalog";

/** A product's picture. The empty text is for places where its name is already beside it. */
export function ProductPicture({ product, named = false }: {
  product: Pick<Product, "image">;
  named?: boolean;
}) {
  const { kind, ref, alt } = product.image;
  const address = kind === "image" ? `/images/${ref}` : `/products/${ref}.svg`;
  return (
    <img className="picture" src={address} alt={named ? "" : alt} width={800} height={800} />
  );
}

export function StorePicture({ image }: { image: { id: string; alt: string } }) {
  return <img src={`/images/${image.id}`} alt={image.alt} />;
}
