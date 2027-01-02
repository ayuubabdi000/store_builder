/** Calls the API from the browser. */

import { tellMenu } from "@/lib/steps";

export type User = { id: string; email: string; terms_needed: boolean; blocked: string | null };

/** How much something is lowered, and when. */
export type DiscountTime = { kind: "percent" | "sum"; value: number; begins: string; ends: string };

/** A code for shoppers, such as "EID10". */
export type DiscountCode = DiscountTime & {
  id: string;
  word: string;
  smallest_minor: number;
  most_uses: number | null;
  once_each: boolean;
  on: boolean;
  used: number;
  revision: number;
};
/** Papers for paid real orders, and for money that went back. */
export type Receipts = {
  month: string;
  months: string[]; // that have any, the newest first
  currency: string;
  total_minor: number;
  tax_minor: number;
  receipts: {
    number: number;
    kind: "paid" | "back";
    order_number: number;
    of: number | null;
    at: string;
    currency: string;
    total_minor: number;
    taxes: { rate: number; amount_minor: number; tax_minor: number }[];
    company: string | null;
    address: string;
  }[];
};

/** What an owner would lose. They are asked before it is saved. */
export type Loss = {
  product_id: string;
  name: string;
  currency: string;
  lost_minor: number;
  pieces: number; // of the order on which so much is lost
  complete: boolean; // if not, it is at least so much
  rate_day: string | null;
};

/** The owner's numbers for a whole store. Nothing means "not known", and zero means free. */
export type Sourcing = {
  margin: number | null;
  kilo_minor: number | null;
  kilo_currency: string | null;
  customs: number | null;
  revision: number;
  currencies: string[];
  rates_day: string;
};

/** Something at a supplier that the owner has not seen yet. */
export type SupplierChange = {
  id: string;
  what: "dearer" | "loss" | "gone" | "changed";
  because: "supplier" | "money" | null; // of a loss
  before_minor: number | null;
  after_minor: number | null;
  currency: string | null;
  at: string;
};

/** Of one piece of the version that earns least. Nothing means "not known", and never zero. */
export type Costs = {
  piece: number | null;
  shipping: number | null;
  customs: number | null;
  other: number;
  known: number;
  complete: boolean;
  price: number;
  price_without_tax: number;
  earned: number | null;
  at_least_lost: number | null;
  first_order: number | null;
  suggested: number | null;
  weight_grams: number | null;
  weight_from: "marketplace" | "owner" | null;
  rate: string | null;
  rate_day: string | null;
  changes: SupplierChange[];
  looked_at: string | null; // the last clear answer
  gone_since: string | null; // the marketplace did not find it any more
  looking: boolean; // the owner waits for an answer now
  can_look: boolean;
  /** What the owner said about this product. It comes before everything else. */
  given: {
    own_minor: number | null;
    own_currency: string | null;
    shipping_minor: number | null;
    shipping_currency: string | null;
    customs: number | null;
    other_minor: number | null;
    weight_grams: number | null;
  };
};

export type Codes = { currency: string; codes: DiscountCode[]; lowered: number };

/** What a table would change. Nothing is saved yet. */
export type TableLook = {
  mark: string; // names exactly what was seen
  currency: string;
  room: number;
  products: {
    rows: number[];
    number: string;
    name: string;
    category: string;
    price_minor: number;
    versions: number;
    pieces: number | null;
    is_new: boolean;
    differences: { what: string; before: string; after: string }[];
  }[];
  mistakes: { row: number; column: string; text: string }[];
  wrong: string;
};

/** How many people looked at a store. */
export type Visitors = {
  days: number;
  visitors: number;
  looked: number; // who opened a product
  carts: number;
  orders: number;
  by_day: { day: string; visitors: number; looked: number; carts: number; orders: number }[];
  opened: { name: string; visitors: number }[];
};

/** Somebody who works in a store that is not theirs. */
export type Helper = {
  id: string;
  email: string;
  orders: boolean;
  products: boolean;
  state: "invited" | "works";
  expires_at: string | null; // of an invitation
};
export type Helpers = { most: number; helpers: Helper[]; link: string | null };

/** Who changed something last. Only in a store with helpers. */
export type ChangedBy = { who: string; at: string };

/** A web address that belongs to the owner. */
export type Domain = {
  offered: boolean;
  old: string | null; // the address that the store has had from the beginning
  address: string | null;
  state: "waiting" | "works" | "lost" | null;
  problem: "no_proof" | "leads_elsewhere" | "leads_nowhere" | "taken" | null;
  proven: boolean;
  looked_at: string | null;
  record_name: string | null;
  record_value: string | null;
  places: string[];
};

/** What a shopper wrote about a product. Owners can answer and report it, and nothing else. */
export type ProductReview = {
  id: string;
  product: string;
  stars: number;
  text: string;
  language: "en" | "so";
  month: string;
  reply: string | null;
  shown: boolean;
  report: { reason: "insult" | "names_somebody" | "no_review"; state: "waiting" | "kept" | "removed"; why: string | null } | null;
};
export type ProductReviews = { count: number; average: number | null; reviews: ProductReview[] };

export type InBoth = Record<"en" | "so", string>;

/** Something in a store that is against the rules, or that a person has to look at. */
export type RuleQuestion = {
  id: string;
  rule: InBoth;
  text: InBoth;
  about: "brief" | "product";
  product: string | null;
  state: "waiting" | "refused";
  answer: string | null;
  objected: boolean;
  can_object: boolean;
};

type Contact = { name: string; email: string; phone: string; whatsapp: boolean };

export type StoreContact = {
  contact: Contact | null;
  automatic: Contact | null; // what publishing makes public, if the owner writes nothing
  due: string | null; // when a store without one goes offline
  suggested: { name: string; email: string; phone: string }; // what the owner has said elsewhere
};

/** One way to pay the owner. Cash has no service, number, or name. */
export type PayMethod = {
  id: string | null;
  kind: "mobile" | "bank" | "cash";
  service: string;
  number: string;
  name: string;
  highest_minor: number | null;
  on: boolean;
};

export type Selling = {
  methods: PayMethod[];
  areas: { id: string; name: string; price_minor: number; time: string }[];
  collect: { on: boolean; place: string; time: string };
  returns: string;
  return_days: number;
  pay_hours: number;
  tax: { rate: number; number: string; address: string }; // the rate in hundredths of a percent
  revision: number;
  currency: string;
  real: { state: "asked" | "given" | "refused" | "stopped"; reason: string | null; asked_at: string | null; decided_at: string | null } | null;
  missing: ("email" | "phone" | "method" | "delivery" | "returns")[];
  takes: "tests" | "real" | "nothing" | "example"; // the version that shoppers see, which may be older than the operator's yes
  /** What the owner has said elsewhere. Nothing of it is saved before the owner saves it. */
  suggested: Record<"number" | "receiver" | "area" | "returns", string | null>;
};

export type Workspace = {
  id: string;
  name: string;
  created_at: string;
  store_status: "draft" | "provisioned" | "live";
  closed_for: ("owner" | "operator" | "deletion" | "contact" | "unpaid")[]; // empty while shoppers can open it
  delete_at: string | null;
  /** What a helper may do here. Nothing for the owner. */
  helps: { orders: boolean; products: boolean } | null;
  way: "own" | "idea"; // whether the owner sold already
};

export type Account = {
  email: string;
  confirmed: boolean;
  silent: boolean; // our emails do not reach this address
  language: "en" | "so";
  created_at: string;
  delete_at: string | null;
  mail: boolean; // Store Builder can send messages
  /** Empty for somebody without limits. */
  use: Partial<Record<"stores" | "online" | "ai" | "searches" | "pictures", { used: number; limit: number; resets_at: string | null }>>;
};

/** What an owner pays the people who run Store Builder. They pay them directly. */
/** Whether reserved power can be bought now. Null for a plan without it (015). */
export type ReservedRoom = "yes" | "not_yet" | null;

/** The power of an owner's stores (015). */
export type Power = {
  possible: boolean;
  reserved: number; // how many stores may have it
  how_to_pay: string | null;
  stores: StorePower[];
};
export type StorePower = {
  workspace_id: string;
  name: string;
  online: boolean;
  power: "shared" | "waits" | "reserved" | "own";
  chosen: boolean;
  fixed_until: string | null;
  server: {
    state: "asked" | "offered" | "paid" | "given" | "refused" | "ended";
    price_minor: number | null;
    currency: string | null;
    months: number | null;
    reference: string | null;
    until: string | null;
    why: string | null;
  } | null;
};

export type Plan = {
  credits_from: string | null; // a day that was announced, and has not come
  credits_on: boolean; // then AI work and publishing need a plan, and AI work costs credits
  state: "none" | "runs" | "late" | "stopped";
  name: string | null;
  paid_until: string | null;
  offline_at: string | null;
  offers: { id: string; name: string; price_minor: number; currency: string; months: number; credits: number | null; limits: Record<"stores" | "online" | "ai" | "searches" | "pictures", number>; reserved: number; reserved_room: ReservedRoom }[];
  how_to_pay: string | null;
  reason: string;
  payments: { name: string; price_minor: number; currency: string; reference: string; state: "waiting" | "confirmed" | "refused"; at: string; why: string | null; credits: number | null }[];
  /** Whether there is a place for a store of theirs, or whether a payment could make one. */
  room: "free" | "upfront" | "none";
  months_needed: number | null; // at least, for "upfront"
  waits: "told" | "paid" | null;
  /** An idea that was sent off and waits for a plan, so that the AI can begin. */
  idea: { workspace_id: string; photos: number } | null;
  /** A finished store that was never online. */
  ready: { workspace_id: string; name: string; own: boolean } | null;
  /** To pay with at once, on the page of the payment service. Empty while that is off. */
  coins: { chain: string; token: string }[];
  checkout: {
    id: string;
    name: string;
    price_minor: number;
    chain: string;
    token: string;
    state: "open" | "seen" | "short" | "ended" | "unclear" | "refused";
    url: string | null;
    expires_at: string;
    due: string;
    received: string | null;
    credits: number | null;
    why: string | null;
  } | null;
};

/** A code when signing in. */
export type SecondStep = { offered: boolean; on_since: string | null; spare_left: number };

/** One place where somebody is signed in. */
export type Device = { id: string; about: string | null; created_at: string; seen_on: string | null; here: boolean };

export type WorkspaceListItem = Workspace & { brief_submitted: boolean; server_lost: boolean };

export type StoreSteps = {
  name: string;
  steps: {
    id: "brief" | "plan" | "brand" | "products" | "pictures" | "store" | "change" | "publish" | "orders" | "stock" | "selling";
    state: "done" | "waiting" | "open" | "locked"; // waiting: the owner has something to do
    count: number | null;
  }[];
};

export type BriefContent = {
  description: string;
  category: string;
  target_customers: string;
  business_name: string;
  style: string;
  currency: string;
  country: string;
};

export type Brief = BriefContent & { updated_at: string; submitted_at: string | null };

export type Job = {
  id: string;
  kind: string;
  status: "queued" | "running" | "waiting_for_approval" | "succeeded" | "failed" | "cancelled";
  steps: { name: string; status: "running" | "done" | "failed" }[];
  waiting_for: string | null;
  questions: string[];
  is_example: boolean;
  error: ApiError | null;
  created_at: string;
};

export const isUnfinished = (job: Job | undefined): job is Job =>
  job !== undefined && ["queued", "running", "waiting_for_approval"].includes(job.status);

/** Why the latest work failed, if this page is about that kind of work. */
export const failureOf = (job: Job | undefined, kinds: string[]): ApiError | null =>
  job?.status === "failed" && kinds.includes(job.kind) ? job.error : null;

/** What AI work costs in one store. `left` is only for its owner. `runs`: whether a plan is paid. */
export type StorePrices = { on: boolean; prices: Record<string, number>; left: number | null; runs: boolean };

export type Purse = { kind: "month" | "bought" | "given"; left: number; until: string };
export type CreditChange = {
  turn: number;
  at: string;
  what: "month" | "bought" | "given" | "removed" | "held" | "back" | "ended";
  amount: number;
  after: number;
  work: string | null;
  store: string | null;
  by: "you" | "helper" | null;
  state: "held" | "charged" | "back" | null;
  why: string | null;
};
export type Credits = {
  on: boolean;
  runs: boolean;
  left: number;
  month: Purse | null;
  others: Purse[];
  next: { amount: number; begins: string } | null;
  changes: CreditChange[];
  more: boolean;
  prices: Record<string, number>;
  /** Only what becomes dearer, and from when. */
  next_prices: { begins: string; credits: Record<string, number> } | null;
  /** What can be bought now. Nothing without a running plan. */
  offer: { credits: number; price_minor: number; currency: string } | null;
} & Pick<Plan, "how_to_pay" | "reason" | "payments" | "coins" | "checkout">;

/** Readable by everybody, from the day on which the operator has announced credits. */
export type OpenPrices = {
  begins: string;
  plans: { name: string; price_minor: number; currency: string; months: number; credits: number; stores: number; online: number; reserved: number; reserved_room: ReservedRoom }[];
  pack: { credits: number; price_minor: number; currency: string } | null;
  work: Record<string, number>;
  next_prices: { begins: string; credits: Record<string, number> } | null;
  example: { name: string; url: string; idea: string; category: string; customers: string } | null;
};

export type Category = {
  name: string;
  count: number;
  price_low_minor: number;
  price_high_minor: number;
  features: string[];
  search_terms: string[];
};

export type BusinessPlan = {
  revision: number;
  is_example: boolean;
  /** What the owner has changed. Everything else is a suggestion. */
  kept: string[];
  confirmed_at: string | null;
  identity: {
    customers: string;
    market: string;
    language: string;
    positioning: string;
    style: string;
    given_name: string;
    name: string;
  };
  plan: { currency: string; quantity_limit: number | null; categories: Category[] };
  commerce: { delivery_area: string; notices: string[]; unsupported: string[] };
  assumptions: string[];
  questions: { question: string; answer: string }[];
};

export type BrandColors = {
  background: string;
  surface: string;
  text: string;
  primary: string;
  accent: string;
};

export type Brand = {
  revision: number;
  approved: boolean;
  earlier_approved: boolean;
  is_example: boolean;
  name: string;
  tagline: string;
  description: string;
  voice: { tone: string; use: string[]; avoid: string[] };
  colors: BrandColors;
  font: string;
  style_words: string[];
  reason: string;
  fonts: string[];
};

export type Availability = "available" | "unavailable";
export type ProductOption = { name: string; values: string[] };
export type ProductVariant = {
  choices: Record<string, string>;
  price_minor: number;
  availability: Availability;
};

export type ProductContent = {
  name: string;
  description: string;
  category: string;
  price_minor: number;
  availability: Availability;
  tax_free: boolean;
  attributes: { name: string; value: string }[];
  options: ProductOption[];
  variants: ProductVariant[];
};

export type Product = ProductContent & {
  id: string;
  revision: number;
  currency: string;
  approved: boolean;
  source: "generated" | "found" | "manual";
  is_example: boolean;
  needs_size: boolean;
  lowered: DiscountTime | null; // also one that has not begun, or is over
  now_minor: number; // what it costs at this moment
  usual_minor: number | null; // the honest price beside a lowered one
  changed: ChangedBy | null;
  held: boolean; // kept from shoppers, because of our rules
  notes: string[];
  image_id: string | null;
  number: string | null; // the owner's own, from a table
  /** Helpers only get what they need for pictures. */
  private: ((Supplier | object) & { photo_url: string | null; photo_rights_confirmed: boolean }) | null;
  costs: Costs | null; // nothing for helpers
};

/** What the marketplace says. Nothing (null) means "not known", and never "no". */
export type SupplierFacts = {
  verified: boolean | null;
  ready_to_ship: boolean | null;
  years: number | null;
  score: number | null; // stars in hundredths
  count: number | null;
  response: number | null; // percent
  on_time: number | null;
  delivery: string | null;
};

export type Supplier = {
  facts: SupplierFacts;
  reason: string | null; // why it was chosen, if the owner did not choose it
  marketplace: string;
  url: string | null;
  supplier_name: string | null;
  cost_minor: number;
  cost_currency: string;
  min_quantity: number | null;
};

export type Catalog = {
  version: string;
  currency: string;
  plan_confirmed: boolean;
  approved: boolean;
  waiting: number;
  retiring: number;
  categories: { name: string; planned: number; found: number }[];
  questions: { category: string; products: string[] }[];
  blocked_by: string[];
  products: Product[];
};

export type SearchResult = {
  marketplace: "alibaba" | "1688";
  listing_id: string;
  title: string;
  cost_minor: number;
  cost_currency: string;
  cost_in_store_currency: number | null;
  suggested_price_minor: number | null;
  min_quantity: number | null;
  supplier_name: string | null;
  facts: SupplierFacts;
  url: string | null;
  photo_url: string | null;
  added: boolean;
};

export type ProductSearch = {
  photo_search: boolean;
  latest: {
    id: string;
    status: Job["status"];
    words: string;
    by_photo: boolean;
    is_example: boolean;
    currency: string;
    rates_day: string;
    results: SearchResult[];
  } | null;
};

export type StoreImage = {
  id: string;
  alt: string;
  width: number;
  height: number;
  is_example: boolean;
  from_supplier: boolean;
  own: boolean; // the owner or a helper brought it in
};

export type ImagePlace = {
  kind: "brand" | "hero" | "banner" | "product";
  product_id: string | null;
  label: string;
  width: number;
  height: number;
  current: StoreImage | null;
  draft: StoreImage | null;
  earlier: StoreImage[];
  more: string[]; // those of them that a product shows too, in order
  supplier_photo: boolean;
};

export type Logo = { id: string; width: number; height: number; colors: string[] };

export type OwnBusiness = {
  name: string;
  what: string;
  phone: string;
  whatsapp: boolean;
  country: string;
  currency: string;
  color: string | null; // as shoppers see it
};

/** A store of somebody who sells already (012). */
export type OwnStore = {
  way: "own" | "idea";
  next: "business" | "products" | "selling" | "look"; // the first step that is not finished
  business: OwnBusiness;
  logo: Logo | null;
  colors: string[]; // to choose from
  look: "strong" | "soft" | "calm" | null;
  photos_allowed: boolean;
  photos_to_ai: boolean;
  needs_plan: boolean;
};

/** A product that began as a photo, and is not complete yet. */
export type PhotoDraft = {
  id: string;
  revision: number;
  position: number;
  photos: string[];
  name: string;
  description: string;
  category: string;
  price_minor: number | null;
  options: { name: string; values: string[] }[];
  suggested: ("name" | "description" | "category")[];
  looked: "done" | "unclear" | "failed" | null; // what came of the AI's look
  missing: ("name" | "price")[];
};

export type PhotoDrafts = {
  drafts: PhotoDraft[];
  currency: string;
  products: number; // that are in the store already
  room: number; // how many more products fit
  over: number; // how many products there are too many, before some photos are put together
  left: number; // how many more pictures fit
  free: boolean; // there is no plan yet, so only a few photos fit
  photos_allowed: boolean;
  photos_to_ai: boolean; // the owner has read where photos go, and wants suggestions
  can_suggest: boolean; // whether an AI can look at photos at all
  to_look_at: number;
};

export type StoreImages = {
  available: boolean;
  ready: boolean; // a brand is needed for the AI
  photos_allowed: boolean; // the owner has said that they may use the photos they bring in
  left: number; // how many more pictures fit
  places: ImagePlace[];
};

export type StoreState = {
  created: boolean;
  version: number | null;
  own_design: boolean; // false while it has the standard one
  changed: boolean; // the brand or pictures are newer than that version
  improved: boolean; // Store Builder has newer pages, such as a cart, than that version
  name: string;
  products: number;
  needs: ("brand" | "products")[];
  language: "en" | "so";
  languages: ("en" | "so")[]; // what it can be
  listed: boolean; // whether search engines may show it
  can_be_listed: boolean;
  pictures: number; // places that have none. A new store fills them, and each one costs extra.
  pictures_on: boolean; // whether pictures can be made at all
  ai_pictures: number; // how many it shows
  way: "own" | "idea"; // whether its owner sold already
  look: "strong" | "soft" | "calm" | null;
};

export type StoreVersion = {
  id: string;
  number: number;
  created_at: string;
  products: number;
  checks: string[]; // the ones that it passed, or empty if it cannot be published
};

export type StoreChange = {
  id: string;
  job_id: string;
  request: string;
  status:
    | "generating"
    | "checking"
    | "ready"
    | "accepted"
    | "discarded"
    | "failed"
    | "refused"
    | "no_change"
    | "cancelled";
  outdated: boolean; // the store changed since, so it cannot be accepted
  summary: string; // what changed, or why nothing did
  notes: string[];
  checks: { name: string; passed: boolean; problems: string[] }[];
  diff: string; // empty in the list of changes
  created_at: string;
};

export type OrderState = "new" | "done" | "canceled";

export type Step = "to_pay" | "to_check" | "to_deliver" | "on_the_way" | "ready" | "delivered" | "canceled";
export type Waiting = Record<"to_check" | "to_deliver" | "under_way" | "to_return" | "to_pay" | "delivered" | "canceled" | "late" | "requests" | "slow_requests", number>;

export type HelpRequest = {
  photos: string[]; // deleted with the shopper's other details
  id: string;
  at: string;
  reason: "not_arrived" | "damaged" | "wrong" | "not_wanted";
  items: { product_name: string; variant_label: string; quantity: number }[];
  text: string;
  state: "asked" | "accepted" | "refused" | "finished";
  most_minor: number; // that can go back for it
  way: "money" | "replace" | null;
  reply: string;
  money_minor: number | null;
  back_to_stock: boolean | null;
  answered_at: string | null;
  finished_at: string | null;
};

export type RealPart = {
  step: Step;
  choices: Step[]; // where the owner can lead it now
  steps: { step: Step; at: string; by: "shopper" | "owner" | "time"; note: string; who: string | null }[]; // who: in a store with helpers
  customer_phone: string | null;
  customer_address: string | null;
  delivery: { kind: "area" | "collect"; name: string; price_minor: number; time: string };
  payment: {
    kind: "mobile" | "bank" | "cash";
    service: string;
    number: string;
    name: string;
    reference: string | null;
    reference_changed: boolean;
    reported_at: string | null;
    arrived_minor: number | null;
    confirmed_at: string | null;
    returned_minor: number;
    returned_at: string | null;
    returned_note: string;
  };
  goods_minor: number;
  paid: boolean;
  missing_minor: number;
  to_return_minor: number;
  pay_until: string | null;
  details_until: string | null;
  requests: HelpRequest[];
  answer: { good: boolean; text: string; at: string } | null;
};

export type Orders = {
  counts: Record<OrderState, number>; // of all orders of the store
  /** How many real orders are at each place. Nothing until the first one. */
  waiting: Waiting | null;
  total: number; // on all pages
  orders: Order[];
};

export type Order = {
  number: number;
  state: OrderState;
  revision: number; // named again with each change
  state_changed_at: string | null;
  customer_name: string | null; // both are deleted after 30 days
  customer_email: string | null;
  currency: string;
  items: {
    product_name: string;
    variant_label: string;
    unit_price_minor: number;
    quantity: number;
    line_total_minor: number;
  }[];
  code: string | null; // that the shopper used
  discount_minor: number;
  total_minor: number;
  created_at: string;
  real: RealPart | null; // nothing for a test
};

/** Other orders with the same payment number: one payment may have been used twice. */
export type OneOrder = Order & { same_reference: number[]; /** Our emails do not reach this shopper. */ mail_silent: boolean };

export type Customer = {
  order: number; // the number of the newest order, which names this customer in an address
  name: string;
  email: string | null;
  phone: string | null;
  is_test: boolean;
  currency: string;
  orders: number;
  total_minor: number; // without canceled orders, and without unpaid real ones
  last_at: string;
};

export type Customers = { total: number; customers: Customer[]; without_details: number };
export type OneCustomer = { customer: Customer; orders: Order[] };

export type StockLine = {
  variant_id: string | null;
  label: string; // empty for a product without versions
  quantity: number | null; // nothing: not counted
  level: "not_counted" | "sold_out" | "low" | "enough";
  changed: ChangedBy | null;
};

export type Stock = { products: { product_id: string; name: string; lines: StockLine[] }[] };

export type Overview = {
  tests: boolean; // whether all of these numbers are of tests
  published: boolean;
  currency: string | null; // nothing before the first order
  days: 7 | 30;
  sales: { now: number; before: number }; // in the same number of days before
  orders: { now: number; before: number };
  by_day: { day: string; sales: number; orders: number }[];
  best_sellers: { product_id: string; name: string; pieces: number; sales: number }[];
  latest: (Pick<Order, "number" | "state" | "total_minor" | "created_at"> & { step: Step | null })[];
  /** Products count as sold out when at least one version is. */
  attention: { new_orders: number; waiting: Waiting | null; sold_out: number; almost_sold_out: number };
};

/** Which emails somebody gets about a store (013). */
export type MailChoice = "orders" | "stock" | "week";
export type MailChoices = Record<MailChoice, boolean> & { offered: MailChoice[]; mail: boolean; newsletters: boolean };
export type Newsletter = {
  id: string;
  subject: string;
  text: string;
  state: "draft" | "sending" | "sent" | "stopped";
  to: number;
  arrived: number;
  spam: number;
  waiting: number;
  sent_at: string | null;
};
export type Newsletters = { readers: number; left: number; days: number; newsletters: Newsletter[] };
export type Reader = { id: string; email: string; since: string };

/** Whether a store can be deleted at once, and what would go (013). */
export type DeleteNow = {
  closed: {
    why: "no_mail" | "blocked" | "reported" | "open_orders" | "not_confirmed" | "address_silent" | "address_new";
    orders: number[];
    until: string | null;
  }[];
  name: string;
  products: number;
  orders: number;
  receipts: number;
  code_needed: boolean;
};

export type Deployments = {
  available: boolean;
  is_example: boolean;
  url: string | null;
  live_version: number | null;
  closed_for: Workspace["closed_for"];
  delete_at: string | null;
  blocked: string | null; // why the operator closed it
  waits: boolean; // goes online by itself as soon as there is a place
  server_lost: boolean; // closed until its server is back, or another one has room
  deployments: {
    id: string;
    version: number;
    status:
      | "queued"
      | "building"
      | "status_unknown"
      | "verifying"
      | "live"
      | "replaced"
      | "failed"
      | "cancelled";
    problem: string | null;
    created_at: string;
  }[];
};

export type ApiError = {
  code: string;
  message: string;
  next_action: string;
  work_saved: boolean;
  job_id?: string;
  fields?: Record<string, string>;
  losses?: Loss[]; // with "below_cost"
};

export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: ApiError };

const unreachable: ApiError = {
  code: "unreachable",
  message: "We could not reach Store Builder.",
  next_action: "Check your connection and try again.",
  work_saved: false,
};

/** `price` is what the button said that this costs in credits. The server refuses any other. */
export async function callApi<T>(method: string, path: string, body?: unknown, price?: number): Promise<ApiResult<T>> {
  const file = body instanceof Blob;
  try {
    const response = await fetch(`/api/v1${path}`, {
      method,
      keepalive: !file, // lets a last save finish while the page closes. Too small for a photo.
      headers: {
        ...(body !== undefined && !file && { "Content-Type": "application/json" }),
        ...(price !== undefined && { "X-Credits": String(price) }),
      },
      body: file ? body : body === undefined ? undefined : JSON.stringify(body),
    });
    if (response.ok && method !== "GET") tellMenu();
    if (response.status === 204) return { ok: true, data: undefined as T };
    const content = await response.json();
    // A refusal by the rules leaves a note on the page, and a new price belongs on the button.
    if (["forbidden", "review_needed", "price_changed", "no_credits"].includes(content?.error?.code)) tellMenu();
    return response.ok
      ? { ok: true, data: content as T }
      : { ok: false, error: (content.error as ApiError) ?? unreachable };
  } catch {
    return { ok: false, error: unreachable };
  }
}

/** Asks for a file, and saves it like any other download. Returns what went wrong, if anything did. */
export async function saveFile(path: string, body: unknown, name: string): Promise<ApiError | null> {
  try {
    const response = await fetch(`/api/v1${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!response.ok) return ((await response.json()).error as ApiError) ?? unreachable;
    const address = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = address;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(address), 60_000);
    return null;
  } catch {
    return unreachable;
  }
}
