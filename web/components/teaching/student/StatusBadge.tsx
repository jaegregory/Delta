"use client";

import type { ReviewStatus } from "@/lib/teaching-types";
import { REVIEW_STATUS_LABEL } from "@/lib/teaching-types";

const STATUS_STYLES: Record<ReviewStatus, string> = {
  completed:
    "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400",
  pending:
    "bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400",
  retry: "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400",
};

export default function StatusBadge({ status }: { status: ReviewStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[status]}`}
    >
      {REVIEW_STATUS_LABEL[status]}
    </span>
  );
}
