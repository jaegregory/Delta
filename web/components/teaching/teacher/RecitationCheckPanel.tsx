"use client";

import { useState, useEffect, useCallback } from "react";
import {
  Shuffle,
  User,
  FileText,
  Loader2,
  Send,
  CheckCircle2,
  Clock,
  AlertCircle,
  RotateCcw,
} from "lucide-react";
import type {
  StudentLessonStatus,
  ArticleSegment,
  RecitationResult,
  SuggestionStrategy,
  RecitationSuggestion,
  SuggestionResponse,
} from "@/lib/teaching-types";
import {
  RECITATION_RESULT_LABEL,
  SUGGESTION_STRATEGY_LABEL,
} from "@/lib/teaching-types";
import { fetchSuggestions } from "@/lib/teacher-teaching-api";

interface Props {
  lessonId: string;
  selectedStudent: StudentLessonStatus | null;
  selectedSegment: ArticleSegment | null;
  allStudents: StudentLessonStatus[];
  allSegments: ArticleSegment[];
  activeStrategy: SuggestionStrategy;
  recording: boolean;
  onSelectStudent: (studentId: string) => void;
  onSelectSegment: (segmentId: string) => void;
  onRecordResult: (result: RecitationResult, note?: string) => void;
  onApplySuggestion: (studentId: string, segmentId: string) => void;
  onChangeStrategy: (strategy: SuggestionStrategy) => void;
}

const RESULT_OPTIONS: { value: RecitationResult; icon: React.ReactNode; color: string }[] = [
  { value: "fluent", icon: <CheckCircle2 className="w-4 h-4" />, color: "emerald" },
  { value: "hesitant", icon: <Clock className="w-4 h-4" />, color: "amber" },
  { value: "omitted", icon: <AlertCircle className="w-4 h-4" />, color: "orange" },
  { value: "retry_required", icon: <RotateCcw className="w-4 h-4" />, color: "red" },
];

const STRATEGIES: SuggestionStrategy[] = ["unchecked_first", "retry_first", "random"];

const STRATEGY_ICON: Record<SuggestionStrategy, React.ReactNode> = {
  unchecked_first: <User className="w-3.5 h-3.5" />,
  retry_first: <RotateCcw className="w-3.5 h-3.5" />,
  random: <Shuffle className="w-3.5 h-3.5" />,
};

export function RecitationCheckPanel({
  lessonId,
  selectedStudent,
  selectedSegment,
  allStudents,
  allSegments,
  activeStrategy,
  recording,
  onSelectStudent,
  onSelectSegment,
  onRecordResult,
  onApplySuggestion,
  onChangeStrategy,
}: Props) {
  const [note, setNote] = useState("");
  const [suggestions, setSuggestions] = useState<RecitationSuggestion[]>([]);
  const [totalRemaining, setTotalRemaining] = useState(0);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);

  // ── 加载建议 ──
  const loadSuggestions = useCallback(async () => {
    setLoadingSuggestions(true);
    try {
      const data = await fetchSuggestions(lessonId, activeStrategy);
      setSuggestions(data.suggestions);
      setTotalRemaining(data.total_remaining);
    } catch {
      // 建议加载失败不影响手动操作
    } finally {
      setLoadingSuggestions(false);
    }
  }, [lessonId, activeStrategy]);

  useEffect(() => {
    loadSuggestions();
  }, [loadSuggestions]);

  // ── 记录结果 ──
  const handleRecord = (result: RecitationResult) => {
    onRecordResult(result, note || undefined);
    setNote("");
  };

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 标题 */}
      <div className="shrink-0 px-4 py-3 border-b border-[var(--border)]">
        <h2 className="font-semibold text-sm text-[var(--foreground)]">抽背台</h2>
        <p className="text-xs text-[var(--muted-foreground)] mt-0.5">
          剩余 {totalRemaining} 项待检查
        </p>
      </div>

      <div className="flex-1 overflow-y-auto">
        {/* ── 策略选择 ── */}
        <div className="px-4 py-3 border-b border-[var(--border)]">
          <p className="text-xs text-[var(--muted-foreground)] mb-2">抽取策略</p>
          <div className="flex gap-1.5">
            {STRATEGIES.map((s) => (
              <button
                key={s}
                onClick={() => onChangeStrategy(s)}
                className={`
                  flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg border transition-colors
                  ${
                    activeStrategy === s
                      ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-foreground)]"
                      : "border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)]"
                  }
                `}
              >
                {STRATEGY_ICON[s]}
                {SUGGESTION_STRATEGY_LABEL[s]}
              </button>
            ))}
          </div>
        </div>

        {/* ── 建议列表 ── */}
        <div className="px-4 py-3 border-b border-[var(--border)]">
          <p className="text-xs text-[var(--muted-foreground)] mb-2">推荐抽取</p>
          {loadingSuggestions ? (
            <div className="flex items-center gap-2 text-sm text-[var(--muted-foreground)] py-2">
              <Loader2 className="w-4 h-4 animate-spin" />
              加载建议…
            </div>
          ) : suggestions.length === 0 ? (
            <p className="text-sm text-[var(--muted-foreground)] py-2">暂无推荐，所有学生已完成检查。</p>
          ) : (
            <div className="space-y-1.5">
              {suggestions.map((sg, i) => (
                <button
                  key={`${sg.student_user_id}-${sg.segment_id}`}
                  onClick={() => onApplySuggestion(sg.student_user_id, sg.segment_id)}
                  className="w-full text-left px-3 py-2 rounded-lg border border-[var(--border)] hover:border-[var(--primary)]/40 bg-[var(--card)] transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-[var(--foreground)]">
                      {sg.student_name}
                    </span>
                    <span className="text-xs text-[var(--muted-foreground)]">
                      {sg.segment_type === "key_sentence" ? "关键句" : sg.segment_type === "paragraph" ? "段落" : sg.segment_type === "vocabulary" ? "词汇" : "语法"}
                    </span>
                  </div>
                  <p className="text-xs text-[var(--foreground)] mt-0.5 line-clamp-1">
                    {sg.segment_content}
                  </p>
                  <p className="text-xs text-[var(--muted-foreground)] mt-0.5">{sg.reason}</p>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* ── 手动选择 ── */}
        <div className="px-4 py-3 border-b border-[var(--border)]">
          <p className="text-xs text-[var(--muted-foreground)] mb-2">手动选择</p>

          {/* 选学生 */}
          <div className="mb-3">
            <p className="text-xs text-[var(--muted-foreground)] mb-1.5">学生</p>
            <div className="flex flex-wrap gap-1.5">
              {allStudents.map((student) => (
                <button
                  key={student.student_user_id}
                  onClick={() => onSelectStudent(student.student_user_id)}
                  className={`
                    px-2.5 py-1 text-xs rounded-lg border transition-colors
                    ${
                      selectedStudent?.student_user_id === student.student_user_id
                        ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-foreground)]"
                        : "border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)]"
                    }
                  `}
                >
                  {student.student_name}
                </button>
              ))}
            </div>
          </div>

          {/* 选片段 */}
          <div>
            <p className="text-xs text-[var(--muted-foreground)] mb-1.5">片段</p>
            <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto">
              {allSegments.map((seg) => (
                <button
                  key={seg.id}
                  onClick={() => onSelectSegment(seg.id)}
                  className={`
                    px-2.5 py-1 text-xs rounded-lg border transition-colors text-left max-w-[200px]
                    ${
                      selectedSegment?.id === seg.id
                        ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-foreground)]"
                        : "border-[var(--border)] text-[var(--foreground)] hover:bg-[var(--muted)]"
                    }
                  `}
                >
                  <span className="line-clamp-1">{seg.content}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ── 底部：当前选中 + 结果按钮 ── */}
      <div className="shrink-0 border-t border-[var(--border)] p-4 space-y-3">
        {/* 当前抽背目标 */}
        <div className="p-3 rounded-lg bg-[var(--muted)] border border-[var(--border)]">
          <div className="flex items-center gap-2 mb-1">
            <User className="w-3.5 h-3.5 text-[var(--muted-foreground)]" />
            <span className="text-sm font-medium text-[var(--foreground)]">
              {selectedStudent ? selectedStudent.student_name : "未选择学生"}
            </span>
          </div>
          <div className="flex items-start gap-2">
            <FileText className="w-3.5 h-3.5 text-[var(--muted-foreground)] mt-0.5" />
            <span className="text-sm text-[var(--foreground)]">
              {selectedSegment ? selectedSegment.content : "未选择片段"}
            </span>
          </div>
        </div>

        {/* 备注 */}
        <div>
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="备注（可选，最多500字）"
            maxLength={500}
            className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] placeholder:text-[var(--muted-foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
          />
        </div>

        {/* 四个结果按钮 */}
        <div className="grid grid-cols-2 gap-2">
          {RESULT_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              onClick={() => handleRecord(opt.value)}
              disabled={recording || !selectedStudent || !selectedSegment}
              className={`
                flex items-center justify-center gap-2 px-3 py-2.5 text-sm font-medium rounded-lg border transition-colors
                disabled:opacity-40 disabled:cursor-not-allowed
                ${
                  opt.value === "fluent"
                    ? "border-emerald-300 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                    : opt.value === "hesitant"
                      ? "border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100"
                      : opt.value === "omitted"
                        ? "border-orange-300 bg-orange-50 text-orange-700 hover:bg-orange-100"
                        : "border-red-300 bg-red-50 text-red-700 hover:bg-red-100"
                }
              `}
            >
              {recording ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                opt.icon
              )}
              {RECITATION_RESULT_LABEL[opt.value]}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
