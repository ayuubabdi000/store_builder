/**
 * What people who bought it here wrote. It is here, and not with the components, so that no design
 * can leave out a bad one, sort them, or change the stars.
 */

import { getReviews } from "./commerce";
import { language, t } from "./text";

const SHOWN = 10;

function Stars({ count }: { count: number }) {
  return (
    <span role="img" aria-label={t.starsOf(String(count))}>
      {"★".repeat(count)}
      {"☆".repeat(5 - count)}
    </span>
  );
}

export async function Reviews({ slug }: { slug: string }) {
  const reviews = await getReviews(slug);
  if (reviews.length === 0) return null;
  const average = (reviews.reduce((sum, one) => sum + one.stars, 0) / reviews.length).toFixed(1);
  return (
    <section className="wide section reviews">
      <h2>{t.reviews}</h2>
      <p>
        <strong>{t.starsOf(average)}</strong>, {t.reviewCount(reviews.length)}
      </p>
      <p>{t.reviewsAll}</p>
      <ul>
        {reviews.slice(0, SHOWN).map((one, index) => (
          <li key={index}>
            <p>
              <Stars count={one.stars} /> {one.month} · {t.boughtHere}
            </p>
            {one.text && <p lang={one.language === language ? undefined : one.language}>{one.text}</p>}
            {one.reply && (
              <p className="reply">
                <strong>{t.ownerAnswers}</strong> {one.reply}
              </p>
            )}
          </li>
        ))}
      </ul>
      {reviews.length > SHOWN && <a href={`/-/reviews?product=${encodeURIComponent(slug)}`}>{t.moreReviews}</a>}
    </section>
  );
}
