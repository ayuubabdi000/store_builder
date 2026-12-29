import { WayOut } from "@/components/Prices";
import type { ApiError } from "@/lib/api";

export function Notice({ error }: { error: ApiError }) {
  return (
    <p className="notice" role="alert">
      <strong>{error.message}</strong> {error.next_action} <WayOut code={error.code} />
    </p>
  );
}
