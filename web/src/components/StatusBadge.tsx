import type { DocumentStatus } from "../api/client";

export function StatusBadge({ status }: { status: DocumentStatus }) {
  return (
    <span className={`badge badge-${status.toLowerCase()}`}>
      {status.replace("_", " ").toLowerCase()}
    </span>
  );
}
