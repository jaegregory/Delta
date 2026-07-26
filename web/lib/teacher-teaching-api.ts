// Delta K12 教师端教学 API 适配层
// 所有函数通过 apiFetch 调用后端真实接口，不依赖 teaching-mock.ts

import { apiFetch } from "./api";
import type {
  Article,
  ArticleSummary,
  Class,
  CreateEvidenceRequest,
  Lesson,
  LessonBrief,
  LessonStatusResponse,
  LessonSummary,
  RecitationEvidence,
  SuggestionResponse,
  SuggestionStrategy,
  PaginatedResponse,
} from "./teaching-types";

const BASE = "/api/v1/teaching";

export interface ArticleAnalysisDraft {
  paragraphs: Array<{ index: number; text: string; teacher_confirmed: boolean }>;
  key_sentences: Array<{ index: number; text: string; paragraph_ref: number; reason: string; teacher_confirmed: boolean }>;
  vocabulary: Array<{ index: number; word_or_phrase: string; part_of_speech: string; definition_hint: string; paragraph_ref: number; teacher_confirmed: boolean }>;
  grammar_notes: Array<{ index: number; title: string; explanation: string; example_sentence: string; paragraph_ref: number; teacher_confirmed: boolean }>;
  lesson_brief_draft: { summary: string; key_vocabulary_review: string[]; key_sentences_review: string[]; parent_draft: string; teacher_confirmed: boolean } | null;
  global_pending_confirmation: true;
  article_id: string;
  status: "draft" | "confirmed";
  generated_at: string;
}

/**
 * AI 暂时不可用时生成“原文待确认草稿”。
 *
 * 这是试用版的可恢复兜底：不声称生成了词汇或语法分析，只把老师提交的
 * 原文按段落保留下来，仍然要求老师确认后才能写入课堂并开始授课。
 */
export function buildManualArticleDraft(
  articleId: string,
  body: string,
  generatedAt = new Date().toISOString(),
): ArticleAnalysisDraft {
  const paragraphs = body
    .split(/\n\s*\n|\n/)
    .map((text) => text.trim())
    .filter(Boolean)
    .map((text, index) => ({
      index,
      text,
      teacher_confirmed: false,
    }));

  return {
    article_id: articleId,
    status: "draft",
    paragraphs,
    key_sentences: [],
    vocabulary: [],
    grammar_notes: [],
    lesson_brief_draft: {
      summary: "AI 暂不可用，已保留老师提交的原文。",
      key_vocabulary_review: [],
      key_sentences_review: [],
      parent_draft: "本节课将围绕老师提供的原文进行学习。",
      teacher_confirmed: false,
    },
    global_pending_confirmation: true,
    generated_at: generatedAt,
  };
}

// ── 用户教学上下文 ──

export interface TeacherClassEntry {
  id: string;
  institution_id: string;
  name: string;
  grade_label: string;
  my_role: string;
  student_count: number;
}

export interface TeacherMembershipEntry {
  institution_id: string;
  institution_name: string;
  institution_role: string;
}

export interface TeacherContext {
  memberships: TeacherMembershipEntry[];
  classes: TeacherClassEntry[];
}

/** GET /api/v1/teaching/me/context */
export async function fetchTeacherContext(): Promise<TeacherContext> {
  const res = await apiFetch(`${BASE}/me/context`);
  if (!res.ok) throw new Error(`获取教学上下文失败 (${res.status})`);
  return res.json();
}

// ── 班级 ──

/** GET /api/v1/teaching/classes/{classId} */
export async function fetchClass(classId: string): Promise<Class> {
  const res = await apiFetch(`${BASE}/classes/${classId}`);
  if (!res.ok) throw new Error(`获取班级失败 (${res.status})`);
  return res.json();
}

// ── 文章 ──

/** GET /api/v1/teaching/classes/{classId}/articles */
export async function fetchArticlesForClass(
  classId: string,
): Promise<ArticleSummary[]> {
  const res = await apiFetch(
    `${BASE}/classes/${classId}/articles?page=1&page_size=20`,
  );
  if (!res.ok) throw new Error(`获取文章列表失败 (${res.status})`);
  const data: PaginatedResponse<ArticleSummary> = await res.json();
  return data.items;
}

/** POST /api/v1/teaching/classes/{classId}/articles */
export async function createArticle(
  classId: string,
  input: { title: string; body: string; source_note?: string; lesson_date?: string },
): Promise<Article> {
  const res = await apiFetch(`${BASE}/classes/${classId}/articles`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) throw new Error(`创建文章失败 (${res.status})`);
  return res.json();
}

/** POST /api/v1/teaching/articles/{articleId}/analysis */
export async function analyzeArticle(
  articleId: string,
  input: { grade_label?: string; lesson_objectives?: string },
): Promise<ArticleAnalysisDraft> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 15_000);
  let res: Response;
  try {
    res = await apiFetch(`${BASE}/articles/${articleId}/analysis`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
      signal: controller.signal,
    });
  } finally {
    window.clearTimeout(timeoutId);
  }
  if (!res.ok) {
    const payload = await res.json().catch(() => null);
    throw new Error(payload?.detail?.message ?? `文章分析失败 (${res.status})`);
  }
  return res.json();
}

/** PUT /api/v1/teaching/articles/{articleId}/segments */
export async function confirmArticleSegments(
  articleId: string,
  segments: Array<Record<string, unknown>>,
): Promise<void> {
  const res = await apiFetch(`${BASE}/articles/${articleId}/segments`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ segments }),
  });
  if (!res.ok) throw new Error(`保存文章片段失败 (${res.status})`);
}

/** PUT /api/v1/teaching/articles/{articleId} */
export async function confirmArticle(articleId: string): Promise<Article> {
  const res = await apiFetch(`${BASE}/articles/${articleId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: "confirmed" }),
  });
  if (!res.ok) throw new Error(`确认文章失败 (${res.status})`);
  return res.json();
}

/** POST /api/v1/teaching/articles/{articleId}/lessons */
export async function startLesson(articleId: string, lessonDate: string): Promise<Lesson> {
  const res = await apiFetch(`${BASE}/articles/${articleId}/lessons`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ lesson_date: lessonDate }),
  });
  if (!res.ok) throw new Error(`启动课堂失败 (${res.status})`);
  return res.json();
}

/** GET /api/v1/teaching/articles/{articleId} */
export async function fetchArticleDetail(
  articleId: string,
): Promise<Article> {
  const res = await apiFetch(`${BASE}/articles/${articleId}`);
  if (!res.ok) throw new Error(`获取文章详情失败 (${res.status})`);
  return res.json();
}

// ── 课堂 ──

/** GET /api/v1/teaching/classes/{classId}/lessons */
export async function fetchLessonsForClass(
  classId: string,
): Promise<LessonSummary[]> {
  const res = await apiFetch(
    `${BASE}/classes/${classId}/lessons?page=1&page_size=20`,
  );
  if (!res.ok) throw new Error(`获取课堂列表失败 (${res.status})`);
  const data: PaginatedResponse<LessonSummary> = await res.json();
  return data.items;
}

/** GET /api/v1/teaching/lessons/{lessonId} */
export async function fetchLesson(lessonId: string): Promise<Lesson> {
  const res = await apiFetch(`${BASE}/lessons/${lessonId}`);
  if (!res.ok) throw new Error(`获取课堂失败 (${res.status})`);
  return res.json();
}

/** PUT /api/v1/teaching/lessons/{lessonId}  — 结束课堂 */
export async function endLesson(lessonId: string): Promise<Lesson> {
  const res = await apiFetch(`${BASE}/lessons/${lessonId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: "completed" }),
  });
  if (!res.ok) throw new Error(`结束课堂失败 (${res.status})`);
  return res.json();
}

// ── 课堂状态 ──

/** GET /api/v1/teaching/lessons/{lessonId}/status */
export async function fetchLessonStatus(
  lessonId: string,
): Promise<LessonStatusResponse> {
  const res = await apiFetch(`${BASE}/lessons/${lessonId}/status`);
  if (!res.ok) throw new Error(`获取课堂状态失败 (${res.status})`);
  return res.json();
}

// ── 抽背建议 ──

/** GET /api/v1/teaching/lessons/{lessonId}/suggestions */
export async function fetchSuggestions(
  lessonId: string,
  strategy: SuggestionStrategy,
): Promise<SuggestionResponse> {
  const res = await apiFetch(
    `${BASE}/lessons/${lessonId}/suggestions?strategy=${strategy}`,
  );
  if (!res.ok) throw new Error(`获取抽背建议失败 (${res.status})`);
  return res.json();
}

// ── 抽背证据 ──

/** POST /api/v1/teaching/lessons/{lessonId}/evidences */
export async function createEvidence(
  lessonId: string,
  req: CreateEvidenceRequest,
): Promise<RecitationEvidence> {
  const res = await apiFetch(`${BASE}/lessons/${lessonId}/evidences`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) throw new Error(`记录抽背结果失败 (${res.status})`);
  return res.json();
}

// ── 课后简报 ──

/** GET /api/v1/teaching/lessons/{lessonId}/brief */
export async function fetchLessonBrief(
  lessonId: string,
): Promise<LessonBrief> {
  const res = await apiFetch(`${BASE}/lessons/${lessonId}/brief`);
  if (!res.ok) throw new Error(`获取课后简报失败 (${res.status})`);
  return res.json();
}
