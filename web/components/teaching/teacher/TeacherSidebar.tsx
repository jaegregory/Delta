"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import {
  BookOpen,
  Users,
  FileText,
  Play,
  PenLine,
} from "lucide-react";
import { fetchTeacherContext } from "@/lib/teacher-teaching-api";

const PREPARE_ITEM = {
  label: "文章准备",
  href: "/teacher/prepare",
  icon: PenLine,
};

export function TeacherSidebar() {
  const router = useRouter();
  const pathname = usePathname();
  const [classSummary, setClassSummary] = useState({
    name: "教师课堂",
    gradeLabel: "",
    studentCount: 0,
  });

  useEffect(() => {
    let cancelled = false;
    fetchTeacherContext()
      .then((context) => {
        const currentClass = context.classes[0];
        if (!cancelled && currentClass) {
          setClassSummary({
            name: currentClass.name,
            gradeLabel: currentClass.grade_label,
            studentCount: currentClass.student_count,
          });
        }
      })
      .catch(() => {
        // 页面主体会展示加载失败；侧栏保留通用标题即可。
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const lessonId = useMemo(() => {
    const match = pathname.match(/^\/teacher\/(?:console|brief)\/([^/]+)/);
    return match?.[1] ?? null;
  }, [pathname]);

  const navItems = useMemo(
    () => [
      PREPARE_ITEM,
      ...(lessonId
        ? [
            {
              label: "本课控制台",
              href: `/teacher/console/${lessonId}`,
              icon: Play,
            },
            {
              label: "课后简报",
              href: `/teacher/brief/${lessonId}`,
              icon: FileText,
            },
          ]
        : []),
    ],
    [lessonId],
  );

  return (
    <aside className="w-[220px] h-full flex flex-col border-r border-[var(--border)] bg-[var(--card)] shrink-0">
      {/* 标题区 */}
      <div className="px-4 py-4 border-b border-[var(--border)]">
        <div className="flex items-center gap-2">
          <BookOpen className="w-5 h-5 text-[var(--primary)]" />
          <span className="font-semibold text-sm text-[var(--foreground)]">
            {classSummary.name}
          </span>
        </div>
        <p className="text-xs text-[var(--muted-foreground)] mt-1">
          {classSummary.gradeLabel || "教师课堂"} · 教师端
        </p>
      </div>

      {/* 导航 */}
      <nav className="flex-1 px-2 py-3 space-y-1 overflow-y-auto">
        {navItems.map((item) => {
          const isActive = pathname.startsWith(
            item.href.replace(/\/[^/]+$/, ""),
          );
          return (
            <button
              key={item.href}
              onClick={() => router.push(item.href)}
              className={`
                w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors
                ${
                  isActive
                    ? "bg-[var(--primary)] text-[var(--primary-foreground)]"
                    : "text-[var(--foreground)] hover:bg-[var(--muted)]"
                }
              `}
            >
              <item.icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      {/* 底部提示 */}
      <div className="px-4 py-3 border-t border-[var(--border)]">
        <div className="flex items-center gap-2 text-xs text-[var(--muted-foreground)]">
          <Users className="w-3.5 h-3.5" />
          <span>{classSummary.studentCount} 名学生</span>
        </div>
      </div>
    </aside>
  );
}
