import { callApi, type ApiError, type Brief, type BriefContent } from "@/lib/api";

const TYPING_PAUSE = 800;
const RETRY_AFTER = 5000;

export type SaverState = {
  content: BriefContent;
  submitted: boolean;
  status: "saved" | "saving" | ApiError;
};

function pickContent(brief: Brief): BriefContent {
  const { description, category, target_customers, business_name, style, currency } = brief;
  return { description, category, target_customers, business_name, style, currency };
}

/** Unsaved text, kept in this browser tab until the server has it. It survives a reload. */
const unsaved = {
  read(path: string): BriefContent | null {
    try {
      return JSON.parse(sessionStorage.getItem(`unsaved:${path}`) ?? "null");
    } catch {
      return null;
    }
  },
  write(path: string, content: BriefContent | null) {
    try {
      if (content) sessionStorage.setItem(`unsaved:${path}`, JSON.stringify(content));
      else sessionStorage.removeItem(`unsaved:${path}`);
    } catch {
      // Storage can be turned off. Normal saving still works.
    }
  },
};

/**
 * Keeps and saves one brief. It lives outside the page, so text typed just before leaving is
 * still saved, and is still there if the person comes straight back.
 */
export class BriefSaver {
  /** What the server sent, which the first drawing of the page must match. */
  readonly initial: SaverState;
  #state: SaverState;
  #stored: string;
  #storedAt: number;
  #running: Promise<ApiError | null> | null = null;
  #timer: ReturnType<typeof setTimeout> | undefined;
  #listeners = new Set<() => void>();

  constructor(
    readonly path: string,
    brief: Brief,
  ) {
    const content = pickContent(brief);
    this.initial = { content, submitted: Boolean(brief.submitted_at), status: "saved" };
    this.#state = this.initial;
    this.#stored = JSON.stringify(content);
    this.#storedAt = Date.parse(brief.updated_at);
  }

  /** Continues with text that had not been saved when the page was closed or reloaded. */
  restore() {
    const content = unsaved.read(this.path);
    if (!content) return;
    this.#set({ content: { ...this.#state.content, ...content }, status: "saving" });
    this.#later(0);
  }

  readonly subscribe = (listener: () => void) => {
    this.#listeners.add(listener);
    return () => void this.#listeners.delete(listener);
  };

  readonly getState = () => this.#state;

  #set(change: Partial<SaverState>) {
    this.#state = { ...this.#state, ...change };
    this.#listeners.forEach((listener) => listener());
  }

  /** Uses a copy loaded from the server, but only if it is newer and nothing is unsaved. */
  adopt(brief: Brief) {
    if (this.#state.status !== "saved" || Date.parse(brief.updated_at) <= this.#storedAt) return;
    this.#remember(brief, JSON.stringify(pickContent(brief)));
    this.#set({ content: pickContent(brief) });
  }

  #remember(brief: Brief, stored: string) {
    this.#stored = stored;
    this.#storedAt = Date.parse(brief.updated_at);
    this.#set({ submitted: Boolean(brief.submitted_at) });
  }

  change(name: keyof BriefContent, value: string) {
    this.#set({ content: { ...this.#state.content, [name]: value }, status: "saving" });
    unsaved.write(this.path, this.#state.content);
    this.#later(TYPING_PAUSE);
  }

  #later(delay: number) {
    clearTimeout(this.#timer);
    this.#timer = setTimeout(() => void this.save(), delay);
  }

  /** One save runs at a time, so an older text never replaces a newer one. */
  save(): Promise<ApiError | null> {
    clearTimeout(this.#timer);
    if (this.#running) return this.#running;
    const work = this.#saveAll();
    this.#running = work;
    // Cleared here, not inside #saveAll, which can finish before the line above has run.
    void work.finally(() => {
      this.#running = null;
    });
    return work;
  }

  async #saveAll(): Promise<ApiError | null> {
    while (JSON.stringify(this.#state.content) !== this.#stored) {
      this.#set({ status: "saving" });
      const sent = JSON.stringify(this.#state.content);
      const result = await callApi<Brief>("PUT", this.path, this.#state.content);
      if (!result.ok) {
        this.#set({ status: result.error });
        this.#later(RETRY_AFTER);
        return result.error;
      }
      this.#remember(result.data, sent);
    }
    unsaved.write(this.path, null);
    if (this.#state.status !== "saved") this.#set({ status: "saved" });
    return null;
  }

  async submit(): Promise<ApiError | null> {
    const failed = await this.save();
    if (failed) return failed;
    const result = await callApi<Brief>("POST", `${this.path}/submit`);
    if (!result.ok) return result.error;
    this.#set({ submitted: true });
    return null;
  }
}

const savers = new Map<string, BriefSaver>();

export function getSaver(path: string, brief: Brief): BriefSaver {
  // The server handles many people, so it must never keep anyone's text.
  if (typeof window === "undefined") return new BriefSaver(path, brief);
  let saver = savers.get(path);
  if (!saver) {
    saver = new BriefSaver(path, brief);
    saver.restore();
    savers.set(path, saver);
  }
  return saver;
}
