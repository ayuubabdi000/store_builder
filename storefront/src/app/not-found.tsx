import Link from "next/link";

export default function NotFound() {
  return (
    <div className="wide section empty">
      <h1>We could not find that page</h1>
      <p>It may have been moved, or the product may be gone.</p>
      <Link className="button" href="/products">
        See all products
      </Link>
    </div>
  );
}
