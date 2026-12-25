"use client";

import { useEffect, useState } from "react";
import type { Job } from "@/lib/api";

const WORKER_IS_LATE = 15_000;

const stepNames: Record<string, string> = {
  business: "Reading your brief and planning the store",
  brand: "Choosing a name, words, colors, and a font",
  product: "Finding products and writing about them",
  review_content: "Checking that everything fits together",
  samples: "Writing example products",
  search: "Searching the marketplaces",
  add_product: "Preparing this product",
  create_image: "Creating a picture. This can take a minute.",
  create_missing_images: "Creating your pictures one by one. They appear below.",
  change_image: "Changing the picture. This can take a minute.",
  use_supplier_photo: "Copying the supplier’s photo",
  arrange_store: "Organizing your store",
  design_change: "Deciding how it should look",
  write_change: "Writing the change",
  check_change: "Building it and opening its pages. This can take a few minutes.",
  check_store: "Building and checking it. This can take a minute.",
  save_store: "Saving it",
  prepare_publish: "Confirming that this is the version you approved",
  upload_store: "Building it where nobody can see it",
  test_store: "Opening its pages to test them",
  go_live: "Putting it online and testing it again",
};

export function Progress({ job }: { job: Job }) {
  const [late, setLate] = useState(false);
  const queued = job.status === "queued";
  useEffect(() => {
    setLate(false);
    if (!queued) return;
    const timer = setTimeout(() => setLate(true), WORKER_IS_LATE);
    return () => clearTimeout(timer);
  }, [queued]);

  return (
    <div role="status">
      <ul className="progress">
        {job.steps.length === 0 && <li data-status="running">Getting ready</li>}
        {job.steps.map((step) => (
          <li key={step.name} data-status={step.status}>
            {stepNames[step.name] ?? step.name}
          </li>
        ))}
      </ul>
      <p className="hint">
        {late
          ? "This is taking longer than usual. The background worker may not be running."
          : "You can close this page. The work continues."}
      </p>
    </div>
  );
}
