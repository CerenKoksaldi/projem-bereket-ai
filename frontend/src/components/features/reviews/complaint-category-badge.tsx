import { cn } from "@/lib/utils";
import type { ReviewRead } from "@/lib/api/client";

type ComplaintCategory = NonNullable<ReviewRead["complaint_category"]>;

interface Props {
  category: ComplaintCategory | null | undefined;
}

const CATEGORY_CONFIG: Record<
  ComplaintCategory,
  { label: string; className: string }
> = {
  logistics: {
    label: "Kargo",
    className:
      "bg-blue-100 text-blue-900 dark:bg-blue-950 dark:text-blue-200",
  },
  packaging: {
    label: "Paketleme",
    className:
      "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  },
  product: {
    label: "Ürün",
    className: "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
  },
  service: {
    label: "Hizmet",
    className:
      "bg-purple-100 text-purple-900 dark:bg-purple-950 dark:text-purple-200",
  },
  praise: {
    label: "Olumlu",
    className:
      "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
  },
};

export function ComplaintCategoryBadge({ category }: Props) {
  if (!category) return null;

  const config = CATEGORY_CONFIG[category];
  if (!config) return null;

  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2 py-0.5 text-[10px] font-medium",
        config.className,
      )}
    >
      {config.label}
    </span>
  );
}
