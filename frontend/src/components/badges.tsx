export function PriorityBadge({ priority }: { priority: string | null }) {
  if (!priority) return <span className="badge neutral">unset</span>;
  return <span className={"badge " + priority.toLowerCase()}>{priority}</span>;
}

export function StatusBadge({ status }: { status: string }) {
  const label = status.replace("_", " ");
  return <span className={"badge " + status}>{label}</span>;
}
