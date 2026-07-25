"use client";

import type { StudentLessonStatus } from "@/lib/teaching-types";
import { RECITATION_RESULT_LABEL } from "@/lib/teaching-types";
import { CheckCircle2, AlertCircle, Clock, RotateCcw } from "lucide-react";

interface Props {
  students: StudentLessonStatus[];
  selectedStudentId: string | null;
  onSelectStudent: (studentId: string) => void;
}

const RESULT_ICON: Record<string, React.ReactNode> = {
  fluent: <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />,
  hesitant: <Clock className="w-3.5 h-3.5 text-amber-500" />,
  omitted: <AlertCircle className="w-3.5 h-3.5 text-orange-500" />,
  retry_required: <RotateCcw className="w-3.5 h-3.5 text-red-500" />,
};

export function StudentStatusGrid({
  students,
  selectedStudentId,
  onSelectStudent,
}: Props) {
  return (
    <div className="grid grid-cols-3 gap-2">
      {students.map((student) => {
        const isSelected = selectedStudentId === student.student_user_id;
        const progressPct = student.total_segments > 0
          ? Math.round((student.checked_count / student.total_segments) * 100)
          : 0;

        return (
          <button
            key={student.student_user_id}
            onClick={() => onSelectStudent(student.student_user_id)}
            className={`
              relative px-3 py-2.5 rounded-lg border text-left transition-all
              ${
                isSelected
                  ? "border-[var(--primary)] bg-[var(--primary)]/10 ring-1 ring-[var(--primary)]/30"
                  : student.needs_retry
                    ? "border-red-300 bg-red-50/50 hover:border-[var(--primary)]/40"
                    : student.checked_count === 0
                      ? "border-[var(--border)] bg-[var(--card)] hover:border-[var(--primary)]/40"
                      : "border-[var(--border)] bg-[var(--card)] hover:border-[var(--primary)]/40"
              }
            `}
          >
            {/* 学生姓名 + 状态图标 */}
            <div className="flex items-center justify-between mb-1">
              <span className="text-sm font-medium text-[var(--foreground)] truncate">
                {student.student_name}
              </span>
              {student.last_result && RESULT_ICON[student.last_result]}
            </div>

            {/* 进度 */}
            <div className="flex items-center gap-2">
              <div className="flex-1 h-1.5 rounded-full bg-[var(--muted)] overflow-hidden">
                <div
                  className="h-full rounded-full bg-[var(--primary)] transition-all"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <span className="text-xs text-[var(--muted-foreground)] tabular-nums">
                {student.checked_count}/{student.total_segments}
              </span>
            </div>

            {/* 需重背标记 */}
            {student.needs_retry && (
              <span className="inline-block mt-1 text-xs text-red-500 font-medium">
                需重背
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
