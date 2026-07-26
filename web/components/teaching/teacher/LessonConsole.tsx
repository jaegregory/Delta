"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import {
  BookOpen,
  Loader2,
  GraduationCap,
} from "lucide-react";
import type {
  Article,
  LessonStatusResponse,
  ArticleSegment,
  RecitationResult,
  SuggestionStrategy,
} from "@/lib/teaching-types";
import { RECITATION_RESULT_LABEL, SEGMENT_TYPE_LABEL } from "@/lib/teaching-types";
import {
  fetchArticleDetail,
  fetchLesson,
  fetchLessonStatus,
  createEvidence,
  endLesson,
} from "@/lib/teacher-teaching-api";
import { StudentStatusGrid } from "./StudentStatusGrid";
import { RecitationCheckPanel } from "./RecitationCheckPanel";

interface Props {
  lessonId: string;
}

export function LessonConsole({ lessonId }: Props) {
  const router = useRouter();

  // ── 数据状态 ──
  const [article, setArticle] = useState<Article | null>(null);
  const [lessonStatus, setLessonStatus] = useState<LessonStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [ending, setEnding] = useState(false);

  // ── 抽背台状态 ──
  const [selectedStudentId, setSelectedStudentId] = useState<string | null>(null);
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);
  const [activeStrategy, setActiveStrategy] = useState<SuggestionStrategy>("unchecked_first");
  const [recording, setRecording] = useState(false);
  const [recordError, setRecordError] = useState<string | null>(null);

  // ── 加载数据 ──
  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      // 先获取课堂信息以得到 article_id
      const lesson = await fetchLesson(lessonId);
      const [articleData, statusData] = await Promise.all([
        fetchArticleDetail(lesson.article_id),
        fetchLessonStatus(lessonId),
      ]);
      setArticle(articleData);
      setLessonStatus(statusData);
    } catch {
      // 错误在 render 层处理
    } finally {
      setLoading(false);
    }
  }, [lessonId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // ── 处理抽背建议 ──
  const handleApplySuggestion = useCallback(
    (studentId: string, segmentId: string) => {
      setSelectedStudentId(studentId);
      setSelectedSegmentId(segmentId);
    },
    [],
  );

  // ── 记录抽背结果 ──
  const handleRecordResult = useCallback(
    async (result: RecitationResult, note?: string) => {
      if (!selectedStudentId || !selectedSegmentId) return;
      setRecording(true);
      setRecordError(null);
      try {
        await createEvidence(lessonId, {
          student_user_id: selectedStudentId,
          segment_id: selectedSegmentId,
          result,
          teacher_note: note ?? null,
        });
        const newStatus = await fetchLessonStatus(lessonId);
        setLessonStatus(newStatus);
      } catch (error) {
        setRecordError(error instanceof Error ? error.message : "记录抽背结果失败，请重试");
      } finally {
        setRecording(false);
      }
    },
    [lessonId, selectedStudentId, selectedSegmentId],
  );

  // ── 结束课堂 ──
  const handleEndLesson = useCallback(async () => {
    if (!window.confirm("确定要结束本节课吗？结束后将生成课后简报和复习任务。")) return;
    setEnding(true);
    try {
      await endLesson(lessonId);
      router.push(`/teacher/brief/${lessonId}`);
    } catch {
      setEnding(false);
    }
  }, [lessonId, router]);

  // ── 选中学生 ──
  const selectedStudent = lessonStatus?.student_statuses.find(
    (s) => s.student_user_id === selectedStudentId,
  ) ?? null;

  // ── 选中片段 ──
  const selectedSegment = article?.segments?.find(
    (s) => s.id === selectedSegmentId,
  ) ?? null;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader2 className="w-8 h-8 animate-spin text-[var(--primary)]" />
        <span className="ml-3 text-[var(--muted-foreground)]">加载课堂数据…</span>
      </div>
    );
  }

  if (!article || !lessonStatus) {
    return (
      <div className="flex items-center justify-center h-full text-[var(--muted-foreground)]">
        无法加载课堂数据，请刷新重试。
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* ── 顶部状态栏 ── */}
      <header className="shrink-0 px-6 py-3 border-b border-[var(--border)] bg-[var(--card)]">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-[var(--primary)]" />
              <h1 className="font-semibold text-[var(--foreground)]">
                {article.title}
              </h1>
            </div>
            <span className="text-xs px-2 py-0.5 rounded-full bg-[var(--primary)]/10 text-[var(--primary)]">
              课堂进行中
            </span>
          </div>
          <div className="flex items-center gap-4 text-sm text-[var(--muted-foreground)]">
            <span className="flex items-center gap-1">
              <GraduationCap className="w-4 h-4" />
              {lessonStatus.student_statuses.length} 名学生
            </span>
            <span className="flex items-center gap-1">
              <BookOpen className="w-4 h-4" />
              {lessonStatus.total_segments} 个片段
            </span>
            <button
              onClick={handleEndLesson}
              disabled={ending}
              className="px-4 py-1.5 text-sm rounded-lg bg-[var(--destructive)] text-[var(--destructive-foreground)] hover:opacity-90 disabled:opacity-50 transition-colors"
            >
              {ending ? "正在结束…" : "结束课堂"}
            </button>
          </div>
          {recordError ? (
            <p role="alert" className="mt-2 text-xs text-[var(--destructive)]">
              {recordError}
            </p>
          ) : null}
        </div>
      </header>

      {/* ── 主体：左右分栏 ── */}
      <div className="flex-1 flex overflow-hidden">
        {/* 左侧：文章信息 + 学生状态 */}
        <div className="flex-1 flex flex-col overflow-hidden border-r border-[var(--border)]">
          {/* 文章片段列表 */}
          <div className="flex-1 overflow-y-auto p-4">
            <h2 className="text-sm font-semibold text-[var(--foreground)] mb-3">
              文章片段
            </h2>
            <div className="space-y-2">
              {article.segments?.map((seg) => (
                <SegmentCard
                  key={seg.id}
                  segment={seg}
                  isSelected={selectedSegmentId === seg.id}
                  onClick={() => setSelectedSegmentId(seg.id)}
                />
              ))}
            </div>
          </div>

          {/* 学生状态网格 */}
          <div className="shrink-0 border-t border-[var(--border)] p-4">
            <h2 className="text-sm font-semibold text-[var(--foreground)] mb-3">
              学生检查状态
            </h2>
            <StudentStatusGrid
              students={lessonStatus.student_statuses}
              selectedStudentId={selectedStudentId}
              onSelectStudent={setSelectedStudentId}
            />
          </div>
        </div>

        {/* 右侧：抽背台 */}
        <div className="w-[420px] shrink-0 flex flex-col overflow-hidden">
          <RecitationCheckPanel
            lessonId={lessonId}
            selectedStudent={selectedStudent}
            selectedSegment={selectedSegment}
            allStudents={lessonStatus.student_statuses}
            allSegments={article.segments ?? []}
            activeStrategy={activeStrategy}
            recording={recording}
            onSelectStudent={setSelectedStudentId}
            onSelectSegment={setSelectedSegmentId}
            onRecordResult={handleRecordResult}
            onApplySuggestion={handleApplySuggestion}
            onChangeStrategy={setActiveStrategy}
          />
        </div>
      </div>
    </div>
  );
}

/** 文章片段卡片 */
function SegmentCard({
  segment,
  isSelected,
  onClick,
}: {
  segment: ArticleSegment;
  isSelected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={`
        w-full text-left px-3 py-2.5 rounded-lg border transition-colors
        ${
          isSelected
            ? "border-[var(--primary)] bg-[var(--primary)]/10"
            : "border-[var(--border)] hover:border-[var(--primary)]/40 bg-[var(--card)]"
        }
      `}
    >
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs text-[var(--muted-foreground)]">
          {SEGMENT_TYPE_LABEL[segment.segment_type]}
        </span>
        <span className="text-xs text-[var(--muted-foreground)]">
          #{segment.sort_order}
        </span>
      </div>
      <p className="text-sm text-[var(--foreground)]">{segment.content}</p>
    </button>
  );
}
