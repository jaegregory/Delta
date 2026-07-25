"use client";

import { useRouter, usePathname } from "next/navigation";
import {
  LayoutDashboard,
  BookOpen,
  Users,
  FileText,
  Play,
} from "lucide-react";

const NAV_ITEMS = [
  {
    label: "工作台",
    href: "/teacher",
    icon: LayoutDashboard,
  },
  {
    label: "本课控制台",
    href: "/teacher/console/l001-0001-0001-0000",
    icon: Play,
  },
  {
    label: "课后简报",
    href: "/teacher/brief/l001-0001-0001-0000",
    icon: FileText,
  },
];

export function TeacherSidebar() {
  const router = useRouter();
  const pathname = usePathname();

  return (
    <aside className="w-[220px] h-full flex flex-col border-r border-[var(--border)] bg-[var(--card)] shrink-0">
      {/* 标题区 */}
      <div className="px-4 py-4 border-b border-[var(--border)]">
        <div className="flex items-center gap-2">
          <BookOpen className="w-5 h-5 text-[var(--primary)]" />
          <span className="font-semibold text-sm text-[var(--foreground)]">
            教师课堂
          </span>
        </div>
        <p className="text-xs text-[var(--muted-foreground)] mt-1">
          初二英语A班 · 王老师
        </p>
      </div>

      {/* 导航 */}
      <nav className="flex-1 px-2 py-3 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/teacher"
              ? pathname === "/teacher"
              : pathname.startsWith(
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
          <span>6 名学生</span>
        </div>
      </div>
    </aside>
  );
}
