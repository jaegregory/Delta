"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp, Lightbulb } from "lucide-react";
import type { ArticleSegment } from "@/lib/teaching-types";
import { SEGMENT_TYPE_LABEL } from "@/lib/teaching-types";
import { generateCloze } from "@/lib/teaching-mock-data";

const SEGMENT_TYPE_COLORS: Record<string, string> = {
  paragraph: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  key_sentence: "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400",
  vocabulary: "bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-400",
  grammar_note: "bg-orange-100 text-orange-700 dark:bg-orange-900/30 dark:text-orange-400",
};

interface SegmentCardProps {
  segment: ArticleSegment;
  defaultExpanded?: boolean;
}

export default function SegmentCard({ segment, defaultExpanded = false }: SegmentCardProps) {
  const [expanded, setExpanded] = useState(defaultExpanded);

  const isVocabOrPhrase =
    segment.segment_type === "vocabulary" || segment.content.length < 15;

  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--card)]">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between p-4 text-left"
      >
        <div className="flex items-center gap-3 min-w-0">
          <span
            className={`shrink-0 rounded-md px-2 py-0.5 text-xs font-medium ${SEGMENT_TYPE_COLORS[segment.segment_type] || SEGMENT_TYPE_COLORS.paragraph}`}
          >
            {SEGMENT_TYPE_LABEL[segment.segment_type]}
          </span>
          <span className="truncate text-sm font-medium text-[var(--foreground)]">
            {segment.content}
          </span>
        </div>
        {expanded ? (
          <ChevronUp className="h-4 w-4 shrink-0 text-[var(--muted-foreground)]" />
        ) : (
          <ChevronDown className="h-4 w-4 shrink-0 text-[var(--muted-foreground)]" />
        )}
      </button>

      {expanded && (
        <div className="border-t border-[var(--border)] px-4 pb-4 pt-3">
          {/* 上下文 */}
          {(segment.context_before || segment.context_after) && (
            <div className="mb-3 rounded-md bg-[var(--muted)] px-3 py-2 text-xs text-[var(--muted-foreground)]">
              {segment.context_before && (
                <span>…{segment.context_before} </span>
              )}
              <span className="font-semibold text-[var(--foreground)]">
                {segment.content}
              </span>
              {segment.context_after && (
                <span> {segment.context_after}…</span>
              )}
            </div>
          )}

          {/* 记忆提示 */}
          <div className="rounded-md border border-amber-200 bg-amber-50 p-3 dark:border-amber-800 dark:bg-amber-950/30">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-amber-700 dark:text-amber-400">
              <Lightbulb className="h-3.5 w-3.5" />
              记忆提示
            </div>
            {isVocabOrPhrase ? (
              <div className="space-y-1.5">
                <p className="text-xs text-amber-600 dark:text-amber-400">
                  短语回忆：试着不看上方原文，回忆这个词汇/短语的拼写和含义。
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs text-amber-600 dark:text-amber-400">
                  挖空自测：试着填写下方空白处
                </p>
                <p className="rounded bg-white/60 px-2.5 py-1.5 font-mono text-sm dark:bg-black/20">
                  {generateCloze(segment.content)}
                </p>
              </div>
            )}
          </div>

          {segment.ai_generated && (
            <p className="mt-2 text-right text-[11px] text-[var(--muted-foreground)]">
              AI 生成 · 教师已确认
            </p>
          )}
        </div>
      )}
    </div>
  );
}
