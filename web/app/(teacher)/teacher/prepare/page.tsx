"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, FileText, Loader2, Sparkles } from "lucide-react";
import {
  analyzeArticle,
  buildManualArticleDraft,
  confirmArticle,
  confirmArticleSegments,
  createArticle,
  fetchTeacherContext,
  startLesson,
  type ArticleAnalysisDraft,
} from "@/lib/teacher-teaching-api";

export default function TeacherPreparePage() {
  const router = useRouter();
  const [classes, setClasses] = useState<Array<{ id: string; name: string; grade_label: string }>>([]);
  const [classId, setClassId] = useState("");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [sourceNote, setSourceNote] = useState("");
  const [lessonDate, setLessonDate] = useState(new Date().toISOString().slice(0, 10));
  const [objectives, setObjectives] = useState("");
  const [articleId, setArticleId] = useState<string | null>(null);
  const [draft, setDraft] = useState<ArticleAnalysisDraft | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchTeacherContext()
      .then((context) => {
        setClasses(context.classes);
        if (context.classes[0]) setClassId(context.classes[0].id);
      })
      .catch(() => setError("无法加载教师班级，请先完成机构和班级初始化。"));
  }, []);

  const selectedClass = useMemo(() => classes.find((item) => item.id === classId), [classId, classes]);

  async function handleCreateAndAnalyze() {
    if (!classId || !title.trim() || !body.trim()) {
      setError("请选择班级，并填写文章标题和正文。 ");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const article = await createArticle(classId, {
        title: title.trim(),
        body: body.trim(),
        source_note: sourceNote.trim(),
        lesson_date: lessonDate,
      });
      setArticleId(article.id);
      try {
        const result = await analyzeArticle(article.id, {
          grade_label: selectedClass?.grade_label,
          lesson_objectives: objectives.trim() || undefined,
        });
        setDraft(result);
      } catch (cause) {
        setDraft(buildManualArticleDraft(article.id, article.body));
        setError(
          `AI 暂时不可用，已保留原文作为待确认草稿。你仍可检查原文后开始课堂。${
            cause instanceof Error && cause.name !== "AbortError" ? `（${cause.message}）` : ""
          }`,
        );
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "文章分析失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmAndStart() {
    if (!articleId || !draft || !confirmed) return;
    setBusy(true);
    setError("");
    try {
      const segments: Array<Record<string, unknown>> = [
        ...draft.paragraphs.map((item) => ({
          content: item.text,
          segment_type: "paragraph",
          sort_order: item.index,
          ai_generated: true,
          teacher_confirmed: true,
        })),
        ...draft.key_sentences.map((item) => ({
          content: item.text,
          segment_type: "key_sentence",
          sort_order: 100 + item.index,
          ai_generated: true,
          teacher_confirmed: true,
        })),
        ...draft.vocabulary.map((item) => ({
          content: `${item.word_or_phrase}（${item.definition_hint}）`,
          segment_type: "vocabulary",
          sort_order: 200 + item.index,
          ai_generated: true,
          teacher_confirmed: true,
        })),
        ...draft.grammar_notes.map((item) => ({
          content: `${item.title}\n${item.explanation}\n${item.example_sentence}`,
          segment_type: "grammar_note",
          sort_order: 300 + item.index,
          ai_generated: true,
          teacher_confirmed: true,
        })),
      ];
      await confirmArticleSegments(articleId, segments);
      await confirmArticle(articleId);
      const lesson = await startLesson(articleId, lessonDate);
      router.push(`/teacher/console/${lesson.id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "确认文章或启动课堂失败");
      setBusy(false);
    }
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-3xl space-y-6 p-6">
        <div><h1 className="flex items-center gap-2 text-xl font-semibold"><FileText className="h-5 w-5 text-[var(--primary)]" />文章准备</h1><p className="mt-1 text-sm text-[var(--muted-foreground)]">粘贴老师已有的课文，AI 只生成待确认草稿。</p></div>
        {error && <div className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-600"><AlertCircle size={16} />{error}</div>}
        {!draft ? (
          <section className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
            <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">班级</span><select value={classId} onChange={(e) => setClassId(e.target.value)} className="w-full rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-2">{classes.length === 0 && <option value="">暂无班级</option>}{classes.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.grade_label}</option>)}</select></label>
            <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">文章标题</span><input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="例如：新概念英语第二册第1课" className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label>
            <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">文章正文</span><textarea value={body} onChange={(e) => setBody(e.target.value)} rows={10} placeholder="粘贴已获授权的课文正文" className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label>
            <div className="grid gap-4 sm:grid-cols-2"><label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">教材/来源备注</span><input value={sourceNote} onChange={(e) => setSourceNote(e.target.value)} className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label><label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">授课日期</span><input type="date" value={lessonDate} onChange={(e) => setLessonDate(e.target.value)} className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label></div>
            <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">本节课目标（可选）</span><input value={objectives} onChange={(e) => setObjectives(e.target.value)} placeholder="例如：掌握一般过去时并背诵全文" className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label>
            <button type="button" onClick={handleCreateAndAnalyze} disabled={busy || !classId} className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm text-[var(--primary-foreground)] disabled:opacity-50">{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}生成待确认教学草稿</button>
          </section>
        ) : (
          <section className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
            <div className="flex items-center justify-between"><div><h2 className="font-semibold">AI 教学草稿</h2><p className="mt-1 text-xs text-[var(--muted-foreground)]">所有内容都必须由老师确认后才会写入课堂片段。</p></div><span className="rounded-full bg-amber-100 px-2 py-1 text-xs text-amber-700">待确认</span></div>
            <div className="grid grid-cols-2 gap-3 text-center sm:grid-cols-4">{[["段落", draft.paragraphs.length], ["关键句", draft.key_sentences.length], ["词汇", draft.vocabulary.length], ["语法", draft.grammar_notes.length]].map(([label, count]) => <div key={label} className="rounded-lg bg-[var(--muted)] px-3 py-2"><p className="text-lg font-semibold">{count}</p><p className="text-xs text-[var(--muted-foreground)]">{label}</p></div>)}</div>
            <div className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--background)] p-4">
              <p className="text-xs font-medium text-[var(--muted-foreground)]">AI 草稿预览（请逐项检查后再确认）</p>
              <div className="space-y-2">
                <h3 className="text-sm font-medium">段落</h3>
                {draft.paragraphs.map((item) => <p key={item.index} className="rounded-lg bg-[var(--card)] px-3 py-2 text-sm leading-relaxed">{item.text}</p>)}
              </div>
              {draft.key_sentences.length > 0 && <div className="space-y-2"><h3 className="text-sm font-medium">关键句</h3>{draft.key_sentences.map((item) => <p key={item.index} className="rounded-lg bg-[var(--card)] px-3 py-2 text-sm">{item.text}<span className="ml-2 text-xs text-[var(--muted-foreground)]">{item.reason}</span></p>)}</div>}
              {draft.vocabulary.length > 0 && <div className="space-y-2"><h3 className="text-sm font-medium">重点词汇</h3>{draft.vocabulary.map((item) => <p key={item.index} className="rounded-lg bg-[var(--card)] px-3 py-2 text-sm"><span className="font-medium">{item.word_or_phrase}</span><span className="ml-2 text-[var(--muted-foreground)]">{item.definition_hint}</span></p>)}</div>}
              {draft.grammar_notes.length > 0 && <div className="space-y-2"><h3 className="text-sm font-medium">语法提示</h3>{draft.grammar_notes.map((item) => <div key={item.index} className="rounded-lg bg-[var(--card)] px-3 py-2 text-sm"><p className="font-medium">{item.title}</p><p className="mt-1 text-[var(--muted-foreground)]">{item.explanation}</p><p className="mt-1 italic">{item.example_sentence}</p></div>)}</div>}
            </div>
            <label className="flex items-start gap-2 rounded-lg border border-amber-300/60 bg-amber-50 px-3 py-3 text-sm text-amber-900"><input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} className="mt-0.5" />我已检查这份草稿，确认将其作为本节课的学习片段。</label>
            <div className="flex gap-2"><button type="button" onClick={handleConfirmAndStart} disabled={!confirmed || busy} className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm text-[var(--primary-foreground)] disabled:opacity-50">{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}确认并开始课堂</button><button type="button" onClick={() => { setDraft(null); setArticleId(null); }} disabled={busy} className="rounded-lg border border-[var(--border)] px-4 py-2 text-sm">重新编辑</button></div>
          </section>
        )}
      </div>
    </div>
  );
}
