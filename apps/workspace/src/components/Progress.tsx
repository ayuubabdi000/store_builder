"use client";

import { useEffect, useState } from "react";
import { CancelPrice } from "@/components/Prices";
import type { Job } from "@/lib/api";

const WORKER_IS_LATE = 15_000;

const stepNames: Record<string, string> = {
  business: "Reading your brief and planning the store",
  brand: "Choosing a name, words, colors, and a font",
  product: "Finding products and writing about them",
  review_content: "Checking that everything fits together",
  samples: "Writing example products",
  search: "Searching Alibaba",
  add_product: "Preparing this product",
  look_at_photos: "Looking at your photos one by one",
  create_image: "Creating a picture. This can take a minute.",
  create_missing_images: "Creating your pictures one by one. They appear below.",
  change_image: "Changing the picture. This can take a minute.",
  use_supplier_photo: "Copying the supplier’s photo",
  make_pictures: "Making the pictures one by one. Each can take a minute.",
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

const STORE_DESIGN = ["design_change", "write_change", "check_change"];

/** The usual order, to show what follows. Kinds with a single step are left out. */
const ORDER: Record<string, string[]> = {
  create_store: ["business", "brand", "search", "product", "review_content"],
  create_products: ["product", "review_content"],
  build_store: ["make_pictures", "arrange_store", ...STORE_DESIGN, "save_store"],
  update_store: ["arrange_store", "check_store", "save_store"],
  make_own_store: ["arrange_store", "check_store", "save_store"],
  edit_store: STORE_DESIGN,
  publish_store: ["prepare_publish", "upload_store", "test_store", "go_live"],
};

const MARKS = { done: "Done", running: "Working", failed: "Did not work" };

function following({ kind, steps }: Job): string[] {
  const order = ORDER[kind] ?? [];
  const places = steps.map((step) => order.indexOf(step.name));
  // The work took another way, so what follows is not known.
  if (places.includes(-1)) return [];
  return order.slice(Math.max(-1, ...places) + 1);
}

export function Progress({ job }: { job: Job }) {
  const [late, setLate] = useState(false);
  const queued = job.status === "queued";
  useEffect(() => {
    setLate(false);
    if (!queued) return;
    const timer = setTimeout(() => setLate(true), WORKER_IS_LATE);
    return () => clearTimeout(timer);
  }, [queued]);

  const later = following(job);
  const done = job.steps.filter((step) => step.status === "done").length;
  const all = Math.max(1, job.steps.length + later.length);
  return (
    <div role="status">
      <div className="progress-bar" aria-hidden="true">
        <span style={{ width: `${(done / all) * 100}%` }} />
      </div>
      <ul className="progress">
        {job.steps.length === 0 && <li data-status="running">Getting ready</li>}
        {job.steps.map((step) => (
          <li key={step.name} data-status={step.status}>
            <span>{stepNames[step.name] ?? step.name}</span>
            <span className="mark-word">{step.name === "make_pictures" && step.status === "failed" ? "Some are missing" : MARKS[step.status]}</span>
          </li>
        ))}
        {later.map((name) => (
          <li key={name} data-status="later">
            <span>{stepNames[name]}</span>
            <span className="hidden-label">Later</span>
          </li>
        ))}
      </ul>
      <p className="hint">
        {late
          ? "This is taking longer than usual. Your work is saved, and you can close this page."
          : "You can close this page. The work continues."}
      </p>
      <CancelPrice job={job} />
    </div>
  );
}
