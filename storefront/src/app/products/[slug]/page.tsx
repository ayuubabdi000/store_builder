import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Choices } from "@/components/Choices";
import { ProductPicture } from "@/components/Picture";
import { getProduct } from "@/lib/commerce";

type Props = PageProps<"/products/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const product = await getProduct((await params).slug);
  return { title: product?.name, description: product?.description.slice(0, 160) };
}

export default async function ProductPage({ params }: Props) {
  const product = await getProduct((await params).slug);
  if (!product) notFound();
  return (
    <article className="wide section product">
      <ProductPicture product={product} />
      <div>
        <h1>{product.name}</h1>
        <Choices product={product} />
        <p className="description">{product.description}</p>
        {product.attributes.length > 0 && (
          <>
            <h2>Details</h2>
            <dl>
              {product.attributes.map(({ name, value }) => (
                <div key={name}>
                  <dt>{name}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </>
        )}
      </div>
    </article>
  );
}
