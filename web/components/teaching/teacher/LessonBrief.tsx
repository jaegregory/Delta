"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import {
  FileText,
  Users,
  AlertCircle,
  CheckCircle2,
  Clock,
  RotateCcw,
  ArrowLeft,
  Loader2,
  BarChart3,
  Edit3,
  RefreshCw,
} from "lucide-react";
import type { LessonBrief, RecitationResult } from "@/lib/teaching-types";
import { RECITATION_RESULT_LABEL } from "@/lib/teaching-types";
import { fetchLessonBrief, fetchLesson } from "@/lib/teacher-teaching-api";

interface Props {
  lessonId: string;
}

const RESULT_COLORS: Record<RecitationResult, string> = {
  fluent: "bg-emerald-500",
  hesitant: "bg-amber-500",
  omitted: "bg-orange-500",
  retry_required: "bg-red-500",
};

export function LessonBriefView({ lessonId }: Props) {
  const router = useRouter();
  const [brief, setBrief] = useState<LessonBrief | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editingDraft, setEditingDraft] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchLessonBrief(lessonId)
      .then((data) => {
        if (!cancelled) setBrief(data);
      })
      .catch(() => {
        if (!cancelled) setError("加载课后简报失败，请刷新重试。");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [lessonId]);

  const handleBackToConsole = useCallback(async () => {
    try {
      const lesson = await fetchLesson(lessonId);
      if (lesson.status === "completed") {
        router.push(`/teacher/console/${lessonId}`);
      }
    } catch {
      router.push(`/teacher/console/${lessonId}`);
    }
  }, [lessonId, router]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader2 className="w-8 h-8 animate-spin text-[var(--primary)]" />
        <span className="ml-3 text-[var(--muted-foreground)]">加载课后简报…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4">
        <AlertCircle className="w-10 h-10 text-[var(--destructive)]" />
        <p className="text-sm text-[var(--muted-foreground)]">{error}</p>
        <button
          onClick={() => window.location.reload()}
          className="flex items-center gap-2 px-4 py-2 text-sm rounded-lg border border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)] transition-colors"
        >
          <RefreshCw className="w-4 h-4" />
          刷新页面
        </button>
      </div>
    );
  }

  if (!brief) {
    return (
      <div className="flex items-center justify-center h-full text-[var(--muted-foreground)]">
        无法加载简报数据。
      </div>
    );
  }

  const totalResults =
    (brief.result_distribution?.fluent ?? 0) +
    (brief.result_distribution?.hesitant ?? 0) +
    (brief.result_distribution?.omitted ?? 0) +
    (brief.result_distribution?.retry_required ?? 0);

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-4xl mx-auto p-6 space-y-6">
        {/* ── 标题与返回 ── */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-[var(--foreground)] flex items-center gap-2">
              <FileText className="w-6 h-6 text-[var(--primary)]" />
              课后简报
            </h1>
            <p className="text-sm text-[var(--muted-foreground)] mt-1">
              {brief.article_title} · {brief.lesson_date}
            </p>
          </div>
          <button
            onClick={handleBackToConsole}
            className="flex items-center gap-1.5 px-3 py-2 text-sm rounded-lg border border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)] transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            返回控制台
          </button>
        </div>

        {/* ── 概览卡片 ── */}
        <div className="grid grid-cols-4 gap-3">
          <StatCard
            icon={<Users className="w-4 h-4" />}
            label="已检查学生"
            value={`${brief.checked_student_count}/${brief.checked_student_count + brief.unchecked_student_ids.length}`}
          />
          <StatCard
            icon={<BarChart3 className="w-4 h-4" />}
            label="抽背记录总数"
            value={`${brief.total_evidences}`}
          />
          <StatCard
            icon={<CheckCircle2 className="w-4 h-4 text-emerald-500" />}
            label="熟练"
            value={`${brief.result_distribution?.fluent ?? 0}`}
          />
          <StatCard
            icon={<RotateCcw className="w-4 h-4 text-red-500" />}
            label="需重背"
            value={`${brief.result_distribution?.retry_required ?? 0}`}
          />
        </div>

        {/* ── 结果分布 ── */}
        <section className="p-4 rounded-xl border border-[var(--border)] bg-[var(--card)]">
          <h2 className="text-sm font-semibold text-[var(--foreground)] mb-3">
            全班抽背结果分布
          </h2>
          <div className="flex items-center gap-1 h-8 rounded-lg overflow-hidden bg-[var(--muted)]">
            {totalResults > 0 ? (
              <>
                {(["fluent", "hesitant", "omitted", "retry_required"] as RecitationResult[]).map(
                  (key) => {
                    const count = brief.result_distribution?.[key] ?? 0;
                    const pct = Math.round((count / totalResults) * 100);
                    if (pct === 0) return null;
                    return (
                      <div
                        key={key}
                        className={`h-full flex items-center justify-center text-xs font-medium text-white ${RESULT_COLORS[key]}`}
                        style={{ width: `${pct}%` }}
                        title={`${RECITATION_RESULT_LABEL[key]}: ${count}`}
                      >
                        {pct >= 8 ? count : ""}
                      </div>
                    );
                  },
                )}
              </>
            ) : (
              <div className="h-full w-full flex items-center justify-center text-xs text-[var(--muted-foreground)]">
                暂无数据
              </div>
            )}
          </div>
          <div className="flex flex-wrap gap-3 mt-3">
            {(["fluent", "hesitant", "omitted", "retry_required"] as RecitationResult[]).map(
              (key) => {
                const count = brief.result_distribution?.[key] ?? 0;
                return (
                  <div key={key} className="flex items-center gap-1.5 text-xs">
                    <span className={`w-2.5 h-2.5 rounded-full ${RESULT_COLORS[key]}`} />
                    <span className="text-[var(--muted-foreground)]">
                      {RECITATION_RESULT_LABEL[key]}
                    </span>
                    <span className="font-medium text-[var(--foreground)]">{count}</span>
                  </div>
                );
              },
            )}
          </div>
        </section>

        {/* ── 问题片段 ── */}
        {brief.top_problem_segments.length > 0 && (
          <section className="p-4 rounded-xl border border-[var(--border)] bg-[var(--card)]">
            <h2 className="text-sm font-semibold text-[var(--foreground)] mb-3 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-red-500" />
              全班高频问题片段
            </h2>
            <div className="space-y-2">
              {brief.top_problem_segments.map((seg) => (
                <div
                  key={seg.segment_id}
                  className="flex items-center justify-between px-3 py-2 rounded-lg bg-red-50 border border-red-200"
                >
                  <span className="text-sm text-[var(--foreground)]">{seg.content}</span>
                  <span className="text-xs font-medium text-red-600 ml-2 shrink-0">
                    {seg.retry_count} 人需重背
                  </span>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* ── 学生概况 ── */}
        <section className="p-4 rounded-xl border border-[var(--border)] bg-[var(--card)]">
          <h2 className="text-sm font-semibold text-[var(--foreground)] mb-3">
            学生个人概况
          </h2>
          <div className="divide-y divide-[var(--border)]">
            {brief.student_summaries.map((student) => (
              <div
                key={student.student_user_id}
                className="flex items-center justify-between py-2.5 first:pt-0 last:pb-0"
              >
                <span className="text-sm font-medium text-[var(--foreground)]">
                  {student.student_name}
                </span>
                <div className="flex items-center gap-3 text-xs text-[var(--muted-foreground)]">
                  <span>检查 {student.evidences_recorded} 项</span>
                  {student.retry_review_count > 0 && (
                    <span className="text-red-500 font-medium">
                      需重背 {student.retry_review_count} 项
                    </span>
                  )}
                  <span>待复习 {student.pending_review_count} 项</span>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* ── 家长简报草稿 ── */}
        <section className="p-4 rounded-xl border border-[var(--border)] bg-[var(--card)]">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-[var(--foreground)] flex items-center gap-2">
              <Edit3 className="w-4 h-4" />
              家长简报草稿
            </h2>
            <button
              onClick={() => setEditingDraft(!editingDraft)}
              className="text-xs px-2.5 py-1 rounded-lg border border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)] transition-colors"
            >
              {editingDraft ? "完成编辑" : "编辑"}
            </button>
          </div>
          {editingDraft ? (
            <textarea
              defaultValue={brief.parent_draft}
              className="w-full h-32 px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--background)] text-[var(--foreground)] resize-y focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
            />
          ) : (
            <p className="text-sm text-[var(--foreground)] leading-relaxed whitespace-pre-wrap">
              {brief.parent_draft}
            </p>
          )}
          <p className="text-xs text-[var(--muted-foreground)] mt-2">
            生成时间：{new Date(brief.generated_at).toLocaleString("zh-CN")}
          </p>
        </section>
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--card)]">
      <div className="flex items-center gap-2 mb-1">
        {icon}
        <span className="text-xs text-[var(--muted-foreground)]">{label}</span>
      </div>
      <p className="text-xl font-bold text-[var(--foreground)] tabular-nums">{value}</p>
    </div>
  );
}
