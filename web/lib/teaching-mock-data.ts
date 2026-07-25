// Delta K12 学生端 Mock 数据
// 类型定义统一来自 teaching-types.ts（教师端为标准版本）
// 此文件仅保留学生端 mock 实例数据与 mock 辅助函数

import type {
  ClassMinimal,
  Article,
  ArticleSummary,
  ArticleSegment,
  RecitationEvidenceDetail,
  ReviewItemDetail,
  ReviewStatus,
  Institution,
  Lesson,
} from "./teaching-types";
import { RECITATION_RESULT_LABEL } from "./teaching-types";

// --- Mock 实例数据 ---

export const mockInstitution: Institution = {
  id: "inst-001",
  name: "阳光英语培训中心",
  created_at: "2026-07-01T00:00:00Z",
  updated_at: "2026-07-20T10:00:00Z",
};

export const mockClassMinimal: ClassMinimal = {
  id: "class-001",
  institution_id: "inst-001",
  name: "初二英语A班",
  grade_label: "八年级",
  teacher_name: "王老师",
  my_role: "student",
  created_at: "2026-07-10T00:00:00Z",
};

export const mockStudentUserId = "s001";

export const mockConfirmedArticle: Article = {
  id: "article-001",
  institution_id: "inst-001",
  class_id: "class-001",
  title: "Lesson 1: A Private Conversation",
  body: "Last week I went to the theatre. I had a very good seat. The play was very interesting. I did not enjoy it. A young man and a young woman were sitting behind me. They were talking loudly. I got very angry. I could not hear the actors. I turned round. I looked at the man and the woman angrily. They did not pay any attention. In the end, I could not bear it. I turned round again. 'I can't hear a word!' I said angrily. 'It's none of your business,' the young man said rudely. 'This is a private conversation!'",
  source_note: "新概念英语第二册第1课，已获授权",
  lesson_date: "2026-07-26",
  teacher_user_id: "t001",
  status: "confirmed",
  created_at: "2026-07-25T10:00:00Z",
  updated_at: "2026-07-25T12:00:00Z",
};

export const mockSegments: ArticleSegment[] = [
  {
    id: "seg-001",
    article_id: "article-001",
    segment_type: "paragraph",
    content: "Last week I went to the theatre. I had a very good seat.",
    sort_order: 1,
    ai_generated: false,
    teacher_confirmed: true,
  },
  {
    id: "seg-002",
    article_id: "article-001",
    segment_type: "paragraph",
    content: "The play was very interesting. I did not enjoy it.",
    sort_order: 2,
    ai_generated: false,
    teacher_confirmed: true,
  },
  {
    id: "seg-003",
    article_id: "article-001",
    segment_type: "key_sentence",
    content: "I had a very good seat.",
    context_before: "Last week I went to the theatre.",
    context_after: "The play was very interesting.",
    sort_order: 3,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg-004",
    article_id: "article-001",
    segment_type: "key_sentence",
    content: "I looked at the man and the woman angrily.",
    sort_order: 4,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg-005",
    article_id: "article-001",
    segment_type: "key_sentence",
    content: "It's none of your business.",
    context_before: "'I can't hear a word!' I said angrily.",
    context_after: "This is a private conversation!",
    sort_order: 5,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg-006",
    article_id: "article-001",
    segment_type: "vocabulary",
    content: "theatre",
    sort_order: 6,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg-007",
    article_id: "article-001",
    segment_type: "vocabulary",
    content: "pay attention",
    sort_order: 7,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg-008",
    article_id: "article-001",
    segment_type: "grammar_note",
    content: "过去进行时：were sitting, were talking",
    sort_order: 8,
    ai_generated: true,
    teacher_confirmed: true,
  },
];

export const mockLesson: Lesson = {
  id: "lesson-001",
  institution_id: "inst-001",
  class_id: "class-001",
  article_id: "article-001",
  teacher_user_id: "t001",
  lesson_date: "2026-07-26",
  status: "completed",
  started_at: "2026-07-26T08:00:00Z",
  ended_at: "2026-07-26T09:30:00Z",
  created_at: "2026-07-26T08:00:00Z",
  updated_at: "2026-07-26T09:30:00Z",
};

export const mockEvidences: RecitationEvidenceDetail[] = [
  {
    id: "ev-001",
    institution_id: "inst-001",
    lesson_id: "lesson-001",
    student_user_id: "s001",
    segment_id: "seg-003",
    student_name: "张三",
    segment_content: "I had a very good seat.",
    segment_type: "key_sentence",
    result: "fluent",
    teacher_note: null,
    recorded_at: "2026-07-26T08:15:00Z",
  },
  {
    id: "ev-002",
    institution_id: "inst-001",
    lesson_id: "lesson-001",
    student_user_id: "s001",
    segment_id: "seg-004",
    student_name: "张三",
    segment_content: "I looked at the man and the woman angrily.",
    segment_type: "key_sentence",
    result: "hesitant",
    teacher_note: "提示了开头两个词后完成",
    recorded_at: "2026-07-26T08:20:00Z",
  },
  {
    id: "ev-003",
    institution_id: "inst-001",
    lesson_id: "lesson-001",
    student_user_id: "s001",
    segment_id: "seg-005",
    student_name: "张三",
    segment_content: "It's none of your business.",
    segment_type: "key_sentence",
    result: "retry_required",
    teacher_note: "完全无法回忆",
    recorded_at: "2026-07-26T08:25:00Z",
  },
  {
    id: "ev-004",
    institution_id: "inst-001",
    lesson_id: "lesson-001",
    student_user_id: "s001",
    segment_id: "seg-006",
    student_name: "张三",
    segment_content: "theatre",
    segment_type: "vocabulary",
    result: "fluent",
    teacher_note: null,
    recorded_at: "2026-07-26T08:30:00Z",
  },
  {
    id: "ev-005",
    institution_id: "inst-001",
    lesson_id: "lesson-001",
    student_user_id: "s001",
    segment_id: "seg-007",
    student_name: "张三",
    segment_content: "pay attention",
    segment_type: "vocabulary",
    result: "omitted",
    teacher_note: "漏了 attention",
    recorded_at: "2026-07-26T08:35:00Z",
  },
];

export const mockReviewItems: ReviewItemDetail[] = [
  {
    id: "review-001",
    institution_id: "inst-001",
    student_user_id: "s001",
    segment_id: "seg-003",
    segment_content: "I had a very good seat.",
    segment_type: "key_sentence",
    evidence_id: "ev-001",
    evidence_result: "fluent",
    article_title: "Lesson 1: A Private Conversation",
    article_id: "article-001",
    review_type: "recall",
    status: "completed",
    due_date: "2026-07-27",
    completed_at: "2026-07-27T19:00:00Z",
    created_at: "2026-07-26T09:00:00Z",
    updated_at: "2026-07-26T09:00:00Z",
  },
  {
    id: "review-002",
    institution_id: "inst-001",
    student_user_id: "s001",
    segment_id: "seg-004",
    segment_content: "I looked at the man and the woman angrily.",
    segment_type: "key_sentence",
    evidence_id: "ev-002",
    evidence_result: "hesitant",
    article_title: "Lesson 1: A Private Conversation",
    article_id: "article-001",
    review_type: "cloze",
    status: "pending",
    due_date: "2026-07-27",
    completed_at: null,
    created_at: "2026-07-26T09:00:00Z",
    updated_at: "2026-07-26T09:00:00Z",
  },
  {
    id: "review-003",
    institution_id: "inst-001",
    student_user_id: "s001",
    segment_id: "seg-005",
    segment_content: "It's none of your business.",
    segment_type: "key_sentence",
    evidence_id: "ev-003",
    evidence_result: "retry_required",
    article_title: "Lesson 1: A Private Conversation",
    article_id: "article-001",
    review_type: "recall",
    status: "retry",
    due_date: "2026-07-28",
    completed_at: null,
    created_at: "2026-07-26T09:00:00Z",
    updated_at: "2026-07-26T09:00:00Z",
  },
  {
    id: "review-004",
    institution_id: "inst-001",
    student_user_id: "s001",
    segment_id: "seg-006",
    segment_content: "theatre",
    segment_type: "vocabulary",
    evidence_id: "ev-004",
    evidence_result: "fluent",
    article_title: "Lesson 1: A Private Conversation",
    article_id: "article-001",
    review_type: "recall",
    status: "completed",
    due_date: "2026-07-27",
    completed_at: "2026-07-27T19:30:00Z",
    created_at: "2026-07-26T09:00:00Z",
    updated_at: "2026-07-26T09:00:00Z",
  },
  {
    id: "review-005",
    institution_id: "inst-001",
    student_user_id: "s001",
    segment_id: "seg-007",
    segment_content: "pay attention",
    segment_type: "vocabulary",
    evidence_id: "ev-005",
    evidence_result: "omitted",
    article_title: "Lesson 1: A Private Conversation",
    article_id: "article-001",
    review_type: "cloze",
    status: "pending",
    due_date: "2026-07-28",
    completed_at: null,
    created_at: "2026-07-26T09:00:00Z",
    updated_at: "2026-07-26T09:00:00Z",
  },
  {
    id: "review-006",
    institution_id: "inst-001",
    student_user_id: "s001",
    segment_id: "seg-008",
    segment_content: "过去进行时：were sitting, were talking",
    segment_type: "grammar_note",
    evidence_id: "ev-005",
    evidence_result: "omitted",
    article_title: "Lesson 1: A Private Conversation",
    article_id: "article-001",
    review_type: "mixed",
    status: "pending",
    due_date: "2026-07-29",
    completed_at: null,
    created_at: "2026-07-26T09:00:00Z",
    updated_at: "2026-07-26T09:00:00Z",
  },
];

export const mockArticleSummaries: ArticleSummary[] = [
  {
    id: "article-001",
    class_id: "class-001",
    title: "Lesson 1: A Private Conversation",
    body_preview: "Last week I went to the theatre. I had a very good seat. The play was very interesting. I did not enjoy it. A young man and...",
    source_note: "新概念英语第二册第1课，已获授权",
    lesson_date: "2026-07-26",
    status: "confirmed",
    created_at: "2026-07-25T10:00:00Z",
  },
];

// --- Mock 辅助函数 ---

export function generateCloze(content: string): string {
  const words = content.split(" ");
  if (words.length <= 2) return content;
  const blankIndex = Math.floor(words.length / 2);
  return words
    .map((w, i) => (i === blankIndex ? "____" : w))
    .join(" ");
}

export function filterReviewsByStatus(
  items: ReviewItemDetail[],
  status: ReviewStatus | "all",
): ReviewItemDetail[] {
  if (status === "all") return items;
  return items.filter((item) => item.status === status);
}

export function countReviewsByStatus(items: ReviewItemDetail[]): Record<ReviewStatus, number> {
  return {
    pending: items.filter((i) => i.status === "pending").length,
    completed: items.filter((i) => i.status === "completed").length,
    retry: items.filter((i) => i.status === "retry").length,
  };
}

export function getEvidenceResultLabel(item: ReviewItemDetail): string {
  return RECITATION_RESULT_LABEL[item.evidence_result!] ?? "";
}

export function submitReviewComplete(
  items: ReviewItemDetail[],
  reviewId: string,
): ReviewItemDetail[] {
  return items.map((item) =>
    item.id === reviewId
      ? {
          ...item,
          status: "completed" as const,
          completed_at: new Date().toISOString(),
        }
      : item,
  );
}
