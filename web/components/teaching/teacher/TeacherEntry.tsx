"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import {
  BookOpen,
  Users,
  GraduationCap,
  ArrowRight,
  Play,
  FileText,
  Clock,
  Loader2,
  AlertCircle,
  BookMarked,
  RefreshCw,
} from "lucide-react";
import type { TeacherDashboard, TeacherArticleEntry, TeacherLessonEntry } from "@/lib/teaching-types";
import {
  fetchTeacherContext,
  fetchArticlesForClass,
  fetchLessonsForClass,
} from "@/lib/teacher-teaching-api";

export function TeacherEntry() {
  const router = useRouter();
  const [dashboard, setDashboard] = useState<TeacherDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const ctx = await fetchTeacherContext();

      // 为每个班级并行拉取文章和课堂列表
      const classEntries = await Promise.all(
        ctx.classes.map(async (c) => {
          const [articles, lessons] = await Promise.all([
            fetchArticlesForClass(c.id).catch(() => []),
            fetchLessonsForClass(c.id).catch(() => []),
          ]);

          const activeLesson = lessons.find((l) => l.status === "in_progress");
          const completedLessons = lessons.filter((l) => l.status === "completed");
          const lastCompleted = completedLessons.length > 0
            ? completedLessons[completedLessons.length - 1]
            : null;

          const recentArticles: TeacherArticleEntry[] = articles.map((a) => ({
            id: a.id,
            title: a.title,
            lessonDate: a.lesson_date,
            status: a.status,
          }));

          const activeLessonEntry: TeacherLessonEntry | null = activeLesson
            ? {
                lessonId: activeLesson.id,
                articleTitle: activeLesson.article_title,
                lessonDate: activeLesson.lesson_date,
              }
            : null;

          const lastCompletedEntry: TeacherLessonEntry | null = lastCompleted
            ? {
                lessonId: lastCompleted.id,
                articleTitle: lastCompleted.article_title,
                lessonDate: lastCompleted.lesson_date,
              }
            : null;

          return {
            classId: c.id,
            className: c.name,
            gradeLabel: c.grade_label,
            studentCount: c.student_count,
            recentArticles,
            activeLesson: activeLessonEntry,
            lastCompletedLesson: lastCompletedEntry,
          };
        }),
      );

      // 从 membership 推断教师姓名（取第一个 teacher 角色的 institution）
      const teacherMem = ctx.memberships.find(
        (m) => m.institution_role === "teacher",
      );
      const teacherName = teacherMem
        ? `${teacherMem.institution_name}教师`
        : "老师";

      setDashboard({ teacherName, classes: classEntries });
    } catch {
      setError("加载教师面板失败，请检查网络后重试。");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleEnterConsole = useCallback(
    (lessonId: string) => {
      router.push(`/teacher/console/${lessonId}`);
    },
    [router],
  );

  const handleViewBrief = useCallback(
    (lessonId: string) => {
      router.push(`/teacher/brief/${lessonId}`);
    },
    [router],
  );

  // ── 加载状态 ──
  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3">
        <Loader2 className="w-8 h-8 animate-spin text-[var(--primary)]" />
        <span className="text-sm text-[var(--muted-foreground)]">正在加载班级数据…</span>
      </div>
    );
  }

  // ── 错误状态 ──
  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4">
        <AlertCircle className="w-10 h-10 text-[var(--destructive)]" />
        <p className="text-sm text-[var(--muted-foreground)]">{error}</p>
        <button
          onClick={loadDashboard}
          className="flex items-center gap-2 px-4 py-2 text-sm rounded-lg border border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)] transition-colors"
        >
          <RefreshCw className="w-4 h-4" />
          重试
        </button>
      </div>
    );
  }

  // ── 空状态 ──
  if (!dashboard || dashboard.classes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4">
        <BookOpen className="w-10 h-10 text-[var(--muted-foreground)]" />
        <p className="text-sm text-[var(--muted-foreground)]">暂无班级数据</p>
        <p className="text-xs text-[var(--muted-foreground)]">
          请联系机构管理员创建班级并添加学生。
        </p>
      </div>
    );
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-4xl mx-auto p-6 space-y-6">
        {/* ── 标题 ── */}
        <div>
          <h1 className="text-xl font-bold text-[var(--foreground)] flex items-center gap-2">
            <GraduationCap className="w-6 h-6 text-[var(--primary)]" />
            教师工作台
          </h1>
          <p className="text-sm text-[var(--muted-foreground)] mt-1">
            {dashboard.teacherName}，下午好。以下是您的班级与课程概况。
          </p>
        </div>

        {/* ── 班级卡片列表 ── */}
        {dashboard.classes.map((cls) => (
          <section
            key={cls.classId}
            className="rounded-xl border border-[var(--border)] bg-[var(--card)] overflow-hidden"
          >
            {/* 班级头部 */}
            <div className="px-5 py-4 border-b border-[var(--border)] bg-[var(--muted)]/50">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-lg bg-[var(--primary)]/10 flex items-center justify-center">
                    <Users className="w-4.5 h-4.5 text-[var(--primary)]" />
                  </div>
                  <div>
                    <h2 className="font-semibold text-[var(--foreground)]">
                      {cls.className}
                    </h2>
                    <p className="text-xs text-[var(--muted-foreground)]">
                      {cls.gradeLabel} · {cls.studentCount} 名学生
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <div className="p-5 space-y-4">
              {/* 当前进行中的课堂 */}
              {cls.activeLesson && (
                <div className="flex items-center justify-between p-3 rounded-lg bg-emerald-50 border border-emerald-200">
                  <div className="flex items-center gap-3">
                    <div className="w-7 h-7 rounded-full bg-emerald-500 flex items-center justify-center">
                      <Play className="w-3.5 h-3.5 text-white" />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-emerald-800">课堂进行中</p>
                      <p className="text-xs text-emerald-600">
                        {cls.activeLesson.articleTitle} · {cls.activeLesson.lessonDate}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleEnterConsole(cls.activeLesson!.lessonId)}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 transition-colors"
                  >
                    进入控制台
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {/* 最近完成的课堂 */}
              {cls.lastCompletedLesson && (
                <div className="flex items-center justify-between p-3 rounded-lg bg-[var(--muted)] border border-[var(--border)]">
                  <div className="flex items-center gap-3">
                    <div className="w-7 h-7 rounded-full bg-[var(--primary)]/20 flex items-center justify-center">
                      <FileText className="w-3.5 h-3.5 text-[var(--primary)]" />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-[var(--foreground)]">最近课堂</p>
                      <p className="text-xs text-[var(--muted-foreground)]">
                        {cls.lastCompletedLesson.articleTitle} · {cls.lastCompletedLesson.lessonDate}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleViewBrief(cls.lastCompletedLesson!.lessonId)}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)] transition-colors"
                  >
                    查看简报
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {/* 近期文章课 */}
              <div>
                <p className="text-xs font-medium text-[var(--muted-foreground)] mb-2 flex items-center gap-1.5">
                  <BookMarked className="w-3.5 h-3.5" />
                  近期文章课
                </p>
                {cls.recentArticles.length === 0 ? (
                  <p className="text-xs text-[var(--muted-foreground)] pl-5">暂无文章课</p>
                ) : (
                  <div className="space-y-1.5">
                    {cls.recentArticles.map((article) => (
                      <div
                        key={article.id}
                        className="flex items-center justify-between pl-5 pr-3 py-1.5"
                      >
                        <div className="flex items-center gap-2">
                          <span className="text-sm text-[var(--foreground)]">
                            {article.title}
                          </span>
                          {article.status === "draft" && (
                            <span className="text-xs px-1.5 py-0.5 rounded bg-amber-100 text-amber-700">
                              草稿
                            </span>
                          )}
                          {article.status === "confirmed" && (
                            <span className="text-xs px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700">
                              已确认
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2 text-xs text-[var(--muted-foreground)]">
                          <Clock className="w-3 h-3" />
                          {article.lessonDate}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
