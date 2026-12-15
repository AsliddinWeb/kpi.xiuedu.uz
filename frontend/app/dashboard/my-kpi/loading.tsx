import { Skeleton } from "@/components/ui/skeleton";

export default function MyKpiLoading() {
  return (
    <div className="space-y-5">
      <Skeleton className="h-28 w-full" />
      <Skeleton className="h-52 w-full" />
      <Skeleton className="h-96 w-full" />
    </div>
  );
}
