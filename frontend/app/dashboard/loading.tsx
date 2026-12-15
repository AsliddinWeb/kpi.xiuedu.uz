import { Skeleton } from "@/components/ui/skeleton";

export default function DashboardLoading() {
  return (
    <div className="space-y-5">
      <Skeleton className="h-52 w-full !rounded-xl" />
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36 !rounded-lg" />)}
      </div>
      <Skeleton className="h-72 w-full !rounded-lg" />
    </div>
  );
}
