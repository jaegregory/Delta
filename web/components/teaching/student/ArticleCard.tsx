"use client";

import Link from "next/link";
import { BookOpen, Calendar } from "lucide-react";
import type { ArticleSummary } from "@/lib/teaching-types";

interface ArticleCardProps {
  article: ArticleSummary;
  segmentCount?: number;
}

export default function ArticleCard({ article, segmentCount }: ArticleCardProps) {
  return (
    <Link
      href={`/student/articles/${article.id}`}
      className="block rounded-lg border border-[var(--border)] bg-[var(--card)] p-4 transition-shadow hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-100 text-blue-600 dark:bg-blue-900/30 dark:text-blue-400">
            <BookOpen className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <h3 className="truncate text-sm font-semibold text-[var(--foreground)]">
              {article.title}
            </h3>
            <p className="mt-0.5 text-xs text-[var(--muted-foreground)]">
              {article.source_note}
            </p>
            <div className="mt-1.5 flex items-center gap-3 text-xs text-[var(--muted-foreground)]">
              <span className="flex items-center gap-1">
                <Calendar className="h-3 w-3" />
                {article.lesson_date}
              </span>
              {segmentCount !== undefined && (
                <span>{segmentCount} 个学习片段</span>
              )}
            </div>
          </div>
        </div>
        <span className="shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400">
          已确认
        </span>
      </div>
    </Link>
  );
}
