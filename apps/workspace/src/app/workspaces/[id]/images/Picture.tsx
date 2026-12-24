import type { ImagePlace, StoreImage } from "@/lib/api";

type Props = { path: string; place: ImagePlace; image: StoreImage | null };

/** One of the store's pictures, in the shape of its place, or a plain tile where there is none. */
export function Picture({ path, place, image }: Props) {
  const shape = { aspectRatio: `${place.width} / ${place.height}` };
  return image ? (
    // Private, and already the right size, so there is nothing for Next.js to improve.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      className="photo"
      style={shape}
      src={`/api/v1${path}/images/${image.id}/file`}
      alt={image.alt}
      loading="lazy"
    />
  ) : (
    <span className="photo none" style={shape}>
      No picture yet
    </span>
  );
}
