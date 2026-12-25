type Props = {
  label: string;
  value: number;
  most: number;
  disabled?: boolean;
  change: (quantity: number) => void;
};

export function Quantity({ label, value, most, disabled, change }: Props) {
  return (
    <label className="field quantity">
      <span>{label}</span>
      <select value={value} disabled={disabled} onChange={(event) => change(Number(event.target.value))}>
        {Array.from({ length: most }, (_, index) => (
          <option key={index}>{index + 1}</option>
        ))}
      </select>
    </label>
  );
}
