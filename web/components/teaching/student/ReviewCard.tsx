"use client";

import { Check, Clock } from "lucide-react";
import type { ReviewItemDetail } from "@/lib/teaching-types";
import {
  REVIEW_TYPE_LABEL,
  SEGMENT_TYPE_LABEL,
  RECITATION_RESULT_LABEL,
} from "@/lib/teaching-types";
import StatusBadge from "./StatusBadge";

interface ReviewCardProps {
  review: ReviewItemDetail;
  onSubmit: (reviewId: string) => void;
  submitting: boolean;
}

export default function ReviewCard({ review, onSubmit, submitting }: ReviewCardProps) {
  const canSubmit = review.status === "pending" || review.status === "retry";

  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--card)] p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="mb-1.5 flex items-center gap-2 flex-wrap">
            <span className="rounded bg-[var(--muted)] px-1.5 py-0.5 text-[11px] font-medium text-[var(--muted-foreground)]">
              {SEGMENT_TYPE_LABEL[review.segment_type!]}
            </span>
            <span className="text-[11px] text-[var(--muted-foreground)]">
              {REVIEW_TYPE_LABEL[review.review_type]}
            </span>
            <StatusBadge status={review.status} />
          </div>

          <p className="text-sm font-medium text-[var(--foreground)]">
            {review.segment_content}
          </p>

          <div className="mt-2 flex items-center gap-3 text-xs text-[var(--muted-foreground)]">
            <span>
              课堂结果：
              <span className="font-medium text-[var(--foreground)]">
                {RECITATION_RESULT_LABEL[review.evidence_result!]}
              </span>
            </span>
            <span className="flex items-center gap-1">
              <Clock className="h-3 w-3" />
              截止 {review.due_date}
            </span>
            {review.completed_at && (
              <span className="text-emerald-600 dark:text-emerald-400">
                完成于 {new Date(review.completed_at).toLocaleDateString("zh-CN")}
              </span>
            )}
          </div>
        </div>

        {canSubmit && (
          <button
            type="button"
            disabled={submitting}
            onClick={() => onSubmit(review.id)}
            className="flex shrink-0 items-center gap-1 rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-emerald-700 disabled:opacity-50"
          >
            <Check className="h-3.5 w-3.5" />
            {submitting ? "提交中…" : "完成复习"}
          </button>
        )}
      </div>
    </div>
  );
}
