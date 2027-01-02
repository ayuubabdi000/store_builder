/** The kinds of AI work, as the operator reads them. */
export const WORKS: Record<string, string> = {
  create_store: "New store: plan, brand, products",
  create_brand: "Brand again",
  create_products: "All products again",
  create_samples: "Example products",
  search_products: "Product search",
  add_product: "One found product",
  create_image: "New picture",
  change_image: "Changed picture",
  create_missing_images: "All missing pictures, for each",
  build_store: "Building a store, without its pictures",
  update_store: "Making a store newer",
  make_own_store: "A store by fixed rules, without AI",
  edit_store: "Design change",
  suggest_from_photos: "Names from photos, for each 5",
};
