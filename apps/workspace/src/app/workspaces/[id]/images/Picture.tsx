import { small } from "@/components/Photo";
import type { ImagePlace, StoreImage } from "@/lib/api";

type Props = { path: string; place: ImagePlace; image: StoreImage | null; full?: boolean };

/** One of the store's pictures, in the shape of its place, or a plain tile where there is none. `full` is for judging it. */
export function Picture({ path, place, image, full = false }: Props) {
  const file = image && `/api/v1${path}/images/${image.id}/file`;
  const shape = { aspectRatio: `${place.width} / ${place.height}` };
  return image && file ? (
    // Private, so Next.js cannot fetch it.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      className="photo"
      style={shape}
      {...(full ? { src: file } : { ...small(file), sizes: "(max-width: 40rem) 45vw, 24rem" })}
      alt={image.alt}
      loading="lazy"
    />
  ) : (
    <span className="photo none" style={shape}>
      No picture yet
    </span>
  );
}
