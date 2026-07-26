"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, BookOpen, Hash } from "lucide-react";
import { fetchStudentArticle } from "@/lib/student-teaching-api";
import type { Article } from "@/lib/teaching-types";
import SegmentCard from "@/components/teaching/student/SegmentCard";

export default function ArticleDetailPage({
  params,
}: {
  params: Promise<{ articleId: string }>;
}) {
  const { articleId } = use(params);
  const [article, setArticle] = useState<Article | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchStudentArticle(articleId)
      .then((data) => {
        if (!cancelled) setArticle(data);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [articleId]);

  if (loading) {
    return <p className="mx-auto max-w-3xl px-4 py-12 text-center text-sm text-[var(--muted-foreground)]">正在加载文章…</p>;
  }

  if (error || !article || article.id !== articleId) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center">
        <p className="text-sm text-[var(--muted-foreground)]">
          文章未找到或尚未确认。
        </p>
        <Link
          href="/student"
          className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-blue-600 hover:text-blue-700 dark:text-blue-400"
        >
          <ArrowLeft className="h-4 w-4" />
          返回首页
        </Link>
      </div>
    );
  }

  const segments = article.segments ?? [];
  const paragraphs = segments.filter((s) => s.segment_type === "paragraph");
  const keyItems = segments.filter(
    (s) => s.segment_type !== "paragraph",
  );

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
      <div>
        <Link
          href="/student"
          className="mb-3 inline-flex items-center gap-1 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)] transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          返回首页
        </Link>
        <h1 className="text-xl font-bold text-[var(--foreground)]">
          {article.title}
        </h1>
        <div className="mt-1.5 flex items-center gap-3 text-xs text-[var(--muted-foreground)]">
          <span>授课日期：{article.lesson_date}</span>
          <span>来源：{article.source_note}</span>
        </div>
      </div>

      <section>
        <div className="mb-3 flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-[var(--muted-foreground)]" />
          <h2 className="text-sm font-semibold text-[var(--foreground)]">
            课文正文
          </h2>
        </div>
        <div className="rounded-lg border border-[var(--border)] bg-[var(--card)] p-5">
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-[var(--foreground)]">
            {article.body}
          </p>
        </div>
      </section>

      {paragraphs.length > 0 && (
        <section>
          <div className="mb-3 flex items-center gap-2">
            <Hash className="h-4 w-4 text-[var(--muted-foreground)]" />
            <h2 className="text-sm font-semibold text-[var(--foreground)]">
              段落划分
            </h2>
          </div>
          <div className="space-y-2">
            {paragraphs
              .sort((a, b) => a.sort_order - b.sort_order)
              .map((seg) => (
                <SegmentCard key={seg.id} segment={seg} />
              ))}
          </div>
        </section>
      )}

      {keyItems.length > 0 && (
        <section>
          <div className="mb-3 flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-[var(--muted-foreground)]" />
            <h2 className="text-sm font-semibold text-[var(--foreground)]">
              学习重点
            </h2>
            <span className="text-xs text-[var(--muted-foreground)]">
              （点击展开查看记忆提示）
            </span>
          </div>
          <div className="space-y-2">
            {keyItems
              .sort((a, b) => a.sort_order - b.sort_order)
              .map((seg) => (
                <SegmentCard key={seg.id} segment={seg} />
              ))}
          </div>
        </section>
      )}
    </div>
  );
}
