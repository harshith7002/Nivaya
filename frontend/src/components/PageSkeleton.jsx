import { Skeleton } from "@/components/ui/skeleton.jsx";

/** Placeholder for a page of forms or records while auth and data load. */
export default function PageSkeleton({ blocks = 2 }) {
  return (
    <div className="grid gap-6" aria-busy="true" aria-label="Loading">
      {Array.from({ length: blocks }, (_, i) => (
        <div key={i} className="grid gap-3 rounded-lg border border-rule bg-surface p-5 shadow-record">
          <Skeleton className="h-5 w-1/3" />
          <Skeleton className="h-3 w-2/3" />
          <Skeleton className="h-11 w-full sm:h-9" />
          <Skeleton className="h-11 w-full sm:h-9" />
        </div>
      ))}
    </div>
  );
}
