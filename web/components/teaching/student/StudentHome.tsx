"use client";

import { useState, useCallback, useEffect } from "react";
import Link from "next/link";
import { BookOpen, ClipboardCheck, ArrowRight } from "lucide-react";
import type { ReviewStatus } from "@/lib/teaching-types";
import { REVIEW_STATUS_LABEL } from "@/lib/teaching-types";
import {
  filterReviewsByStatus,
  countReviewsByStatus,
} from "@/lib/teaching-mock-data";
import {
  completeStudentReview,
  fetchStudentArticles,
  fetchStudentContext,
  fetchStudentReviews,
} from "@/lib/student-teaching-api";
import type { ArticleSummary, ReviewItemDetail } from "@/lib/teaching-types";
import ArticleCard from "./ArticleCard";
import ReviewCard from "./ReviewCard";

type FilterStatus = ReviewStatus | "all";

const FILTER_TABS: { key: FilterStatus; label: string }[] = [
  { key: "all", label: "全部" },
  { key: "pending", label: "待完成" },
  { key: "completed", label: "已完成" },
  { key: "retry", label: "需重背" },
];

export default function StudentHome() {
  const [reviewItems, setReviewItems] = useState<ReviewItemDetail[]>([]);
  const [articles, setArticles] = useState<ArticleSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState<FilterStatus>("all");
  const [submittingId, setSubmittingId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function loadData() {
      setLoading(true);
      setError(null);
      try {
        const [context, reviews] = await Promise.all([
          fetchStudentContext(),
          fetchStudentReviews(),
        ]);
        const firstClass = context.classes[0];
        const classArticles = firstClass
          ? await fetchStudentArticles(firstClass.id)
          : [];
        if (!cancelled) {
          setReviewItems(reviews);
          setArticles(classArticles);
        }
      } catch {
        if (!cancelled) setError("加载学习数据失败，请刷新重试。");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadData();
    return () => {
      cancelled = true;
    };
  }, []);

  const counts = countReviewsByStatus(reviewItems);
  const filteredReviews = filterReviewsByStatus(reviewItems, statusFilter);

  const handleSubmit = useCallback(async (reviewId: string) => {
    setSubmittingId(reviewId);
    try {
      const completed = await completeStudentReview(reviewId);
      setReviewItems((prev) =>
        prev.map((item) => (item.id === reviewId ? { ...item, ...completed } : item)),
      );
    } catch {
      setError("提交复习结果失败，请重试。");
    } finally {
      setSubmittingId(null);
    }
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <p className="text-sm text-[var(--muted-foreground)]">正在加载学习内容…</p>
      </div>
    );
  }

  if (error && articles.length === 0 && reviewItems.length === 0) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <p className="text-sm text-[var(--muted-foreground)]">{error}</p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-8 px-4 py-6">
      {/* 当前文章 */}
      <section>
        <div className="mb-3 flex items-center gap-2">
          <BookOpen className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <h2 className="text-base font-semibold text-[var(--foreground)]">
            当前文章
          </h2>
        </div>

        {articles.length === 0 ? (
          <p className="rounded-lg border border-dashed border-[var(--border)] p-6 text-center text-sm text-[var(--muted-foreground)]">
            暂无已确认的文章，请等待老师准备课程内容。
          </p>
        ) : (
          <div className="space-y-3">
            {articles.map((article) => (
              <ArticleCard
                key={article.id}
                article={article}
              />
            ))}
          </div>
        )}
      </section>

      {/* 我的复习 */}
      <section>
        <div className="mb-3 flex items-center gap-2">
          <ClipboardCheck className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
          <h2 className="text-base font-semibold text-[var(--foreground)]">
            我的复习
          </h2>
        </div>

        {/* 状态汇总 */}
        <div className="mb-3 grid grid-cols-3 gap-2">
          {(["pending", "completed", "retry"] as ReviewStatus[]).map((status) => (
            <div
              key={status}
              className="rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-2 text-center"
            >
              <div className="text-lg font-bold text-[var(--foreground)]">
                {counts[status]}
              </div>
              <div className="text-xs text-[var(--muted-foreground)]">
                {REVIEW_STATUS_LABEL[status]}
              </div>
            </div>
          ))}
        </div>

        {/* 筛选标签 */}
        <div className="mb-3 flex gap-1.5 overflow-x-auto pb-1">
          {FILTER_TABS.map((tab) => {
            const count =
              tab.key === "all" ? reviewItems.length : counts[tab.key];
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setStatusFilter(tab.key)}
                className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                  statusFilter === tab.key
                    ? "bg-blue-600 text-white"
                    : "bg-[var(--muted)] text-[var(--muted-foreground)] hover:bg-[var(--border)]"
                }`}
              >
                {tab.label}
                <span className="ml-1 opacity-70">{count}</span>
              </button>
            );
          })}
        </div>

        {/* 复习列表 */}
        {filteredReviews.length === 0 ? (
          <p className="rounded-lg border border-dashed border-[var(--border)] p-6 text-center text-sm text-[var(--muted-foreground)]">
            {statusFilter === "all"
              ? "暂无复习项目，完成课堂抽背后将自动生成。"
              : `没有${REVIEW_STATUS_LABEL[statusFilter]}的复习项目。`}
          </p>
        ) : (
          <div className="space-y-2.5">
            {filteredReviews.map((review) => (
              <ReviewCard
                key={review.id}
                review={review}
                onSubmit={handleSubmit}
                submitting={submittingId === review.id}
              />
            ))}
          </div>
        )}

        {/* 跳转文章详情 */}
        {articles.length > 0 && (
          <div className="mt-4 text-center">
            <Link
              href={`/student/articles/${articles[0].id}`}
              className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 dark:text-blue-400"
            >
              查看完整文章与记忆提示
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        )}
      </section>
    </div>
  );
}
