import Link from "next/link";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "我的学习 — Delta 智学伴",
};

export default function StudentLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[var(--background)]">
      <header className="shrink-0 border-b border-[var(--border)] bg-[var(--card)]">
        <div className="mx-auto flex h-12 max-w-3xl items-center justify-between px-4">
          <Link
            href="/student"
            className="text-sm font-semibold text-[var(--foreground)] hover:text-blue-600 dark:hover:text-blue-400 transition-colors"
          >
            Delta 智学伴
          </Link>
          <nav className="flex items-center gap-1">
            <Link
              href="/student"
              className="rounded-md px-3 py-1.5 text-xs font-medium text-[var(--foreground)] hover:bg-[var(--muted)] transition-colors"
            >
              文章准备
            </Link>
          </nav>
        </div>
      </header>
      <main className="flex-1 overflow-y-auto">{children}</main>
    </div>
  );
}
