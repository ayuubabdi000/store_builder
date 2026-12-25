import { config } from "./config";
import { family, readableOn } from "./theme";

const { accent } = config.brand.colors;

/**
 * Says on every page that this is a test store. It is here, and not with the components, because a
 * store's own design may never remove or hide it. Important rules in a layer win over all rules
 * outside of one, and a store's own styles may not use layers.
 */
const LOCKED = `@layer locked {
  html, body { margin: 0 !important; opacity: 1 !important; visibility: visible !important;
    transform: none !important; filter: none !important; clip-path: none !important; }
  .test-notice, .test-notice p { all: initial !important; display: block !important;
    color: ${readableOn(accent, config.brand.colors)} !important;
    font: 14px/1.6 ${family(config.brand.font)} !important; text-align: center !important; }
  .test-notice { position: relative !important; z-index: 2147483647 !important;
    padding: 6px 16px !important; background: ${accent} !important; }
  .test-notice::before, .test-notice::after, .test-notice p::before, .test-notice p::after {
    content: none !important; }
}`;

export function TestNotice() {
  return (
    <>
      <style>{LOCKED}</style>
      <div className="test-notice" role="note">
        {config.pages.notices.map((notice) => (
          <p key={notice}>{notice}</p>
        ))}
      </div>
    </>
  );
}
