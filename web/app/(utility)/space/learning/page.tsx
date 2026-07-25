"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslation } from "react-i18next";
import {
  GraduationCap,
  Loader2,
  RotateCcw,
  Trash2,
  CircleCheck,
  CircleDot,
  Circle,
  MessageSquare,
  Plus,
  Search,
} from "lucide-react";

import {
  fetchAllProgress,
  fetchLearningReport,
  fetchMasteryMap,
  deleteProgress,
  redoProgress,
  fetchMarbleSubjects,
  importFromMarble,
  searchMarbleTopics,
  type MarbleSubject,
  type MarbleTopic,
  type LearningReport,
  type ProgressSummary,
  type MasteryMapResult,
  type ObjectiveStatus,
} from "@/lib/learning-api";

/**
 * Mastery Path dashboard — the persistent "screen" of the mastery experience.
 *
 * The tutoring itself runs on the chat agent loop (pick "Mastery Path" mode in
 * Chat); this page is the map of where the learner stands. It reads the
 * gate-accurate snapshot from ``/progress/{id}/map`` (per-type status computed
 * by ``deeptutor.learning.policy``) so the colours here agree with the gate the
 * tutor enforces. A path is keyed by its chat session, so "Continue" reopens
 * that session in mastery mode.
 */
export default function MasteryPathPage() {
  const { i18n } = useTranslation();
  const zh = i18n.language?.toLowerCase().startsWith("zh");
  const tr = useCallback((cn: string, en: string) => (zh ? cn : en), [zh]);
  const router = useRouter();

  const [paths, setPaths] = useState<ProgressSummary[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<MasteryMapResult | null>(null);
  const [report, setReport] = useState<LearningReport | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [showMarbleCreator, setShowMarbleCreator] = useState(false);
  const [marbleSubjects, setMarbleSubjects] = useState<MarbleSubject[]>([]);
  const [marbleTopics, setMarbleTopics] = useState<MarbleTopic[]>([]);
  const [marbleSubject, setMarbleSubject] = useState("");
  const [marbleQuery, setMarbleQuery] = useState("");
  const [marbleGrade, setMarbleGrade] = useState("");
  const [selectedMarbleTopic, setSelectedMarbleTopic] =
    useState<MarbleTopic | null>(null);
  const [includeSoftPrerequisites, setIncludeSoftPrerequisites] = useState(false);
  const [loadingMarble, setLoadingMarble] = useState(false);
  const [creatingMarblePath, setCreatingMarblePath] = useState(false);
  const [marbleError, setMarbleError] = useState("");

  const loadList = useCallback(async () => {
    setLoadingList(true);
    try {
      const result = await fetchAllProgress();
      const withContent = result.summaries
        .filter((s) => s.kp_count > 0)
        .sort((a, b) => b.updated_at - a.updated_at);
      setPaths(withContent);
      setSelected((prev) => prev ?? withContent[0]?.book_id ?? null);
    } catch {
      setPaths([]);
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    if (!showMarbleCreator || marbleSubjects.length > 0) return;
    fetchMarbleSubjects().then(setMarbleSubjects).catch(() => {
      setMarbleError(
        tr("暂时无法加载 Marble 图谱。", "Unable to load the Marble catalog."),
      );
    });
  }, [marbleSubjects.length, showMarbleCreator, tr]);

  useEffect(() => {
    if (!selected) {
      setDetail(null);
      setReport(null);
      return;
    }
    let cancelled = false;
    setLoadingDetail(true);
    fetchMasteryMap(selected)
      .then((result) => {
        if (!cancelled) setDetail(result);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      })
      .finally(() => {
        if (!cancelled) setLoadingDetail(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selected]);

  useEffect(() => {
    if (!selected) return;
    let cancelled = false;
    fetchLearningReport(selected)
      .then((result) => {
        if (!cancelled) setReport(result);
      })
      .catch(() => {
        if (!cancelled) setReport(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selected]);

  const handleDelete = useCallback(
    async (pathId: string) => {
      if (
        !window.confirm(
          tr("确定删除这条精通之路？", "Delete this mastery path?"),
        )
      )
        return;
      await deleteProgress(pathId);
      if (selected === pathId) setSelected(null);
      await loadList();
    },
    [selected, loadList, tr],
  );

  const handleRedo = useCallback(
    async (pathId: string) => {
      if (
        !window.confirm(
          tr(
            "重置进度？知识点保留，但掌握度与复习计划清空。",
            "Reset progress? Objectives are kept, but mastery and reviews are cleared.",
          ),
        )
      )
        return;
      await redoProgress(pathId);
      const result = await fetchMasteryMap(pathId);
      setDetail(result);
    },
    [tr],
  );

  const handleSearchMarble = useCallback(async () => {
    setLoadingMarble(true);
    setMarbleError("");
    try {
      const result = await searchMarbleTopics(marbleQuery, marbleSubject);
      setMarbleTopics(result.topics);
    } catch {
      setMarbleError(
        tr("暂时无法搜索 Marble 图谱。", "Unable to search the Marble catalog."),
      );
    } finally {
      setLoadingMarble(false);
    }
  }, [marbleQuery, marbleSubject, tr]);

  const handleCreateMarblePath = useCallback(async () => {
    if (!selectedMarbleTopic) return;
    setCreatingMarblePath(true);
    setMarbleError("");
    const pathId = `marble_${selectedMarbleTopic.id}_${Date.now()}`;
    try {
      await importFromMarble(
        pathId,
        [selectedMarbleTopic.id],
        includeSoftPrerequisites,
        { education_stage: "primary", grade: marbleGrade },
      );
      setShowMarbleCreator(false);
      setSelectedMarbleTopic(null);
      await loadList();
      setSelected(pathId);
    } catch {
      setMarbleError(
        tr("创建学习路径失败，请稍后重试。", "Unable to create the learning path."),
      );
    } finally {
      setCreatingMarblePath(false);
    }
  }, [includeSoftPrerequisites, loadList, selectedMarbleTopic, tr]);

  return (
    <div className="flex h-full">
      {/* Path list */}
      <aside className="w-64 shrink-0 border-r border-[var(--border)] flex flex-col">
        <header className="px-4 py-3 border-b border-[var(--border)]">
          <div className="flex items-center gap-2 text-[var(--foreground)]">
            <GraduationCap className="w-4 h-4" />
            <h1 className="text-sm font-semibold">
              {tr("精通之路", "Mastery Path")}
            </h1>
          </div>
          <p className="mt-1 text-xs text-[var(--muted-foreground)]">
            {tr(
              "掌握式学习：硬门槛 + 间隔复习",
              "Mastery-based learning: hard gate + spaced review",
            )}
          </p>
          <button
            onClick={() => {
              setShowMarbleCreator(true);
              setMarbleError("");
            }}
            className="mt-3 w-full flex items-center justify-center gap-1.5 px-2 py-1.5 text-xs rounded-md border border-[var(--border)] hover:bg-[var(--accent)] cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            {tr("从国际学习图谱创建", "Create from learning catalog")}
          </button>
        </header>
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {loadingList ? (
            <div className="flex items-center justify-center py-8 text-[var(--muted-foreground)]">
              <Loader2 className="w-4 h-4 animate-spin" />
            </div>
          ) : paths.length === 0 ? (
            <p className="px-2 py-3 text-xs text-[var(--muted-foreground)] leading-relaxed">
              {tr(
                "还没有精通之路。去「对话」选择 Mastery Path 模式，让导师根据你的材料建一条。",
                "No paths yet. Open Chat, pick Mastery Path mode, and ask the tutor to build one from your materials.",
              )}
            </p>
          ) : (
            paths.map((path) => (
              <button
                key={path.book_id}
                onClick={() => setSelected(path.book_id)}
                className={`w-full text-left px-3 py-2 rounded-md transition-colors cursor-pointer ${
                  selected === path.book_id
                    ? "bg-[var(--primary)]/10 ring-1 ring-[var(--primary)]/30"
                    : "hover:bg-[var(--accent)]"
                }`}
              >
                <div className="truncate text-sm text-[var(--foreground)]">
                  {path.name}
                </div>
                <div className="mt-0.5 text-xs text-[var(--muted-foreground)]">
                  {path.kp_count} {tr("个知识点", "objectives")} ·{" "}
                  {path.avg_mastery_pct}%
                </div>
              </button>
            ))
          )}
        </div>
        <footer className="p-2 border-t border-[var(--border)]">
          <button
            onClick={() => router.push("/home")}
            className="w-full flex items-center justify-center gap-1.5 px-3 py-2 text-sm rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] hover:opacity-90 transition-opacity cursor-pointer"
          >
            <MessageSquare className="w-3.5 h-3.5" />
            {tr("新建（在对话中）", "New (in Chat)")}
          </button>
        </footer>
      </aside>

      {/* Selected path map */}
      <section className="flex-1 overflow-y-auto">
        {loadingDetail ? (
          <div className="flex items-center justify-center h-full text-[var(--muted-foreground)]">
            <Loader2 className="w-5 h-5 animate-spin" />
          </div>
        ) : !detail ? (
          <div className="flex flex-col items-center justify-center h-full text-center px-6 text-[var(--muted-foreground)]">
            <GraduationCap className="w-10 h-10 mb-3 opacity-40" />
            <p className="text-sm max-w-sm leading-relaxed">
              {tr(
                "选择一条精通之路查看进度地图，或在「对话」里用 Mastery Path 模式开始。",
                "Select a path to see its progress map, or start one in Chat with Mastery Path mode.",
              )}
            </p>
          </div>
        ) : (
          <MapView
            result={detail}
            report={report}
            zh={!!zh}
            tr={tr}
            onContinue={() =>
              selected && router.push(`/home/${encodeURIComponent(selected)}`)
            }
            onRedo={() => selected && handleRedo(selected)}
            onDelete={() => selected && handleDelete(selected)}
          />
        )}
      </section>
      {showMarbleCreator && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4">
          <div className="w-full max-w-xl rounded-lg border border-[var(--border)] bg-[var(--background)] shadow-xl">
            <div className="flex items-start justify-between gap-4 border-b border-[var(--border)] px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-[var(--foreground)]">
                  {tr("从 Marble 国际学习图谱创建", "Create from Marble learning catalog")}
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-[var(--muted-foreground)]">
                  {tr(
                    "Marble 是国际小学学习参考，不是中国课标或教材；系统会先加入所选主题的前置知识。",
                    "Marble is an international primary-learning reference, not a national curriculum or textbook. Prerequisites are added first.",
                  )}
                </p>
              </div>
              <button
                onClick={() => setShowMarbleCreator(false)}
                className="text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)] cursor-pointer"
              >
                {tr("关闭", "Close")}
              </button>
            </div>
            <div className="space-y-3 px-5 py-4">
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_auto]">
                <select
                  value={marbleSubject}
                  onChange={(event) => setMarbleSubject(event.target.value)}
                  className="rounded-md border border-[var(--border)] bg-transparent px-3 py-2 text-sm"
                >
                  <option value="">{tr("全部学科", "All subjects")}</option>
                  {marbleSubjects.map((subject) => (
                    <option key={subject.subject} value={subject.subject}>
                      {subject.subject} ({subject.topic_count})
                    </option>
                  ))}
                </select>
                <div className="flex gap-2">
                  <input
                    value={marbleQuery}
                    onChange={(event) => setMarbleQuery(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") handleSearchMarble();
                    }}
                    placeholder={tr("搜索主题", "Search topics")}
                    className="min-w-0 flex-1 rounded-md border border-[var(--border)] bg-transparent px-3 py-2 text-sm"
                  />
                  <button
                    onClick={handleSearchMarble}
                    disabled={loadingMarble}
                    className="flex items-center gap-1 rounded-md bg-[var(--primary)] px-3 py-2 text-xs text-[var(--primary-foreground)] disabled:opacity-60 cursor-pointer"
                  >
                    {loadingMarble ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
                    {tr("搜索", "Search")}
                  </button>
                </div>
              </div>
              <label className="block text-xs text-[var(--muted-foreground)]">
                {tr("学习年级（可选）", "Learner grade (optional)")}
                <input
                  value={marbleGrade}
                  onChange={(event) => setMarbleGrade(event.target.value)}
                  placeholder={tr("例如：五年级", "For example: Grade 5")}
                  className="mt-1 w-full rounded-md border border-[var(--border)] bg-transparent px-3 py-2 text-sm"
                />
              </label>
              <div className="max-h-52 overflow-y-auto rounded-md border border-[var(--border)] p-1">
                {marbleTopics.length === 0 ? (
                  <p className="px-2 py-5 text-center text-xs text-[var(--muted-foreground)]">
                    {tr("选择学科或输入关键词后搜索。", "Choose a subject or enter a search term.")}
                  </p>
                ) : (
                  marbleTopics.map((topic) => (
                    <button
                      key={topic.id}
                      onClick={() => setSelectedMarbleTopic(topic)}
                      className={`w-full rounded px-2 py-2 text-left text-sm cursor-pointer ${
                        selectedMarbleTopic?.id === topic.id
                          ? "bg-[var(--primary)]/10"
                          : "hover:bg-[var(--accent)]"
                      }`}
                    >
                      <div className="text-[var(--foreground)]">{topic.name}</div>
                      <div className="mt-0.5 text-xs text-[var(--muted-foreground)]">
                        {topic.subject} · {topic.type}
                      </div>
                    </button>
                  ))
                )}
              </div>
              <label className="flex items-start gap-2 text-xs text-[var(--muted-foreground)]">
                <input
                  type="checkbox"
                  checked={includeSoftPrerequisites}
                  onChange={(event) => setIncludeSoftPrerequisites(event.target.checked)}
                  className="mt-0.5"
                />
                {tr("同时加入推荐性的软前置知识", "Also include recommended soft prerequisites")}
              </label>
              {marbleError && <p className="text-xs text-red-500">{marbleError}</p>}
            </div>
            <div className="flex justify-end gap-2 border-t border-[var(--border)] px-5 py-3">
              <button
                onClick={() => setShowMarbleCreator(false)}
                className="rounded-md px-3 py-2 text-sm hover:bg-[var(--accent)] cursor-pointer"
              >
                {tr("取消", "Cancel")}
              </button>
              <button
                onClick={handleCreateMarblePath}
                disabled={!selectedMarbleTopic || creatingMarblePath}
                className="flex items-center gap-1.5 rounded-md bg-[var(--primary)] px-3 py-2 text-sm text-[var(--primary-foreground)] disabled:opacity-60 cursor-pointer"
              >
                {creatingMarblePath && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                {tr("创建学习路径", "Create learning path")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

const STATUS_META: Record<
  ObjectiveStatus,
  { cn: string; en: string; className: string }
> = {
  mastered: { cn: "已掌握", en: "Mastered", className: "text-green-500" },
  learning: { cn: "学习中", en: "Learning", className: "text-yellow-500" },
  new: {
    cn: "未开始",
    en: "Not started",
    className: "text-[var(--muted-foreground)]",
  },
};

const ACTION_LABEL: Record<string, { cn: string; en: string }> = {
  probe: { cn: "先探查是否已掌握", en: "Probe — test out first" },
  practice: { cn: "练习直到达标", en: "Practice until the gate clears" },
  assess: { cn: "用自己的话解释", en: "Explain it in your own words" },
  review: { cn: "到期复习", en: "Due for review" },
  answer_pending: {
    cn: "有待回答的问题",
    en: "A question is awaiting your answer",
  },
  complete: { cn: "已全部掌握 🎉", en: "All mastered 🎉" },
};

function StatusIcon({ status }: { status: ObjectiveStatus }) {
  const cls = `w-3 h-3 shrink-0 ${STATUS_META[status].className}`;
  if (status === "mastered") return <CircleCheck className={cls} />;
  if (status === "learning") return <CircleDot className={cls} />;
  return <Circle className={cls} />;
}

function MapView({
  result,
  report,
  zh,
  tr,
  onContinue,
  onRedo,
  onDelete,
}: {
  result: MasteryMapResult;
  report: LearningReport | null;
  zh: boolean;
  tr: (cn: string, en: string) => string;
  onContinue: () => void;
  onRedo: () => void;
  onDelete: () => void;
}) {
  const { map, next } = result;
  const pct = map.counts.total
    ? Math.round((map.counts.mastered / map.counts.total) * 100)
    : 0;
  const action = ACTION_LABEL[next.action] ?? {
    cn: next.reason,
    en: next.reason,
  };

  return (
    <div className="max-w-2xl mx-auto px-6 py-5">
      {/* Header: progress + next + actions */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 text-sm text-[var(--muted-foreground)]">
            <span>
              {map.counts.mastered}/{map.counts.total}{" "}
              {tr("已掌握", "mastered")}
            </span>
            {map.due_reviews > 0 && (
              <span className="text-yellow-600">
                · {map.due_reviews} {tr("项待复习", "due for review")}
              </span>
            )}
          </div>
          <div className="mt-1.5 h-1.5 w-full rounded-full bg-[var(--accent)] overflow-hidden">
            <div
              className="h-full bg-green-500 transition-all"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <button
            onClick={onRedo}
            title={tr("重置进度", "Reset progress")}
            className="p-1.5 rounded-md text-[var(--muted-foreground)] hover:bg-[var(--accent)] cursor-pointer"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
          <button
            onClick={onDelete}
            title={tr("删除", "Delete")}
            className="p-1.5 rounded-md text-[var(--muted-foreground)] hover:bg-red-500/10 hover:text-red-500 cursor-pointer"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Next step */}
      <button
        onClick={onContinue}
        className="mt-4 w-full text-left rounded-lg border border-[var(--border)] hover:border-[var(--primary)]/40 hover:bg-[var(--accent)] p-3 transition-colors cursor-pointer"
      >
        <div className="text-xs text-[var(--muted-foreground)]">
          {tr("接下来", "Next")}
        </div>
        <div className="mt-0.5 text-sm font-medium text-[var(--foreground)]">
          {next.action === "complete"
            ? tr(action.cn, action.en)
            : `${next.knowledge_point_name} — ${tr(action.cn, action.en)}`}
        </div>
        <div className="mt-1 text-xs text-[var(--primary)]">
          {tr("在对话中继续辅导 →", "Continue tutoring in Chat →")}
        </div>
      </button>

      {report && <LearningReportCard report={report} tr={tr} />}

      {/* Module / objective map */}
      <div className="mt-5 space-y-4">
        {map.modules.map((module) => (
          <div key={module.id}>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-medium text-[var(--foreground)]">
                {module.name}
              </h3>
              <span className="text-xs text-[var(--muted-foreground)]">
                {module.mastered}/{module.total}
              </span>
            </div>
            <div className="mt-1.5 space-y-1">
              {module.knowledge_points.map((kp) => (
                <div
                  key={kp.id}
                  className="flex items-center gap-2 px-2 py-1 rounded-md text-sm"
                >
                  <StatusIcon status={kp.status} />
                  <span className="flex-1 truncate text-[var(--foreground)]">
                    {kp.name}
                  </span>
                  <span className="text-[10px] uppercase tracking-wide text-[var(--muted-foreground)]">
                    {kp.type}
                  </span>
                  <span
                    className={`text-xs ${STATUS_META[kp.status].className}`}
                  >
                    {zh ? STATUS_META[kp.status].cn : STATUS_META[kp.status].en}
                  </span>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function LearningReportCard({
  report,
  tr,
}: {
  report: LearningReport;
  tr: (cn: string, en: string) => string;
}) {
  const contextLine = [
    report.context.grade,
    report.context.subject,
    report.context.learning_goal,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <section className="mt-5 rounded-lg border border-[var(--border)] bg-[var(--accent)]/35 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-medium text-[var(--foreground)]">
            {tr("学习报告", "Learning report")}
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-[var(--muted-foreground)]">
            {contextLine ||
              tr(
                "尚未填写年级、学科或学习目标。",
                "No grade, subject, or learning goal has been recorded yet.",
              )}
          </p>
        </div>
        <span className="rounded-full bg-[var(--background)] px-2 py-1 text-xs text-[var(--muted-foreground)]">
          {report.summary.complete
            ? tr("已完成", "Complete")
            : tr("进行中", "In progress")}
        </span>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <ReportMetric
          label={tr("已掌握", "Mastered")}
          value={`${report.summary.mastered_objectives}/${report.summary.total_objectives}`}
        />
        <ReportMetric
          label={tr("学习中", "Learning")}
          value={String(report.summary.learning_objectives)}
        />
        <ReportMetric
          label={tr("待复习", "Due reviews")}
          value={String(report.summary.due_reviews)}
        />
        <ReportMetric
          label={tr("待订正", "Open errors")}
          value={String(report.summary.active_error_records)}
        />
      </div>

      {report.needs_attention.length > 0 && (
        <div className="mt-4 border-t border-[var(--border)] pt-3">
          <p className="text-xs font-medium text-[var(--foreground)]">
            {tr("需要加强", "Needs attention")}
          </p>
          <div className="mt-1.5 space-y-1">
            {report.needs_attention.map((point) => (
              <div
                key={point.id}
                className="flex items-center justify-between gap-3 text-xs text-[var(--muted-foreground)]"
              >
                <span className="truncate">{point.name}</span>
                <span className="shrink-0 tabular-nums">
                  {Math.round(point.mastery * 100)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

function ReportMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2.5 py-2">
      <div className="text-[11px] text-[var(--muted-foreground)]">{label}</div>
      <div className="mt-0.5 text-sm font-semibold tabular-nums text-[var(--foreground)]">
        {value}
      </div>
    </div>
  );
}
