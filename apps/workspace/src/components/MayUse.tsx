/** The owner's word that they may use what they bring in. Asked once for each store. */
export function MayUse({ checked, change }: { checked: boolean; change: (checked: boolean) => void }) {
  return (
    <label className="check">
      <input type="checkbox" checked={checked} onChange={(event) => change(event.target.checked)} />
      I may use these pictures: I made them, or I have permission. This counts for everything that I add to this store.
    </label>
  );
}
