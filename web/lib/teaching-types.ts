// Delta K12 教学 API 类型定义
// 与 docs/specs/2026-07-25-delta-k12-teaching-api-contract.md 字段一致

// ── 枚举 ──

/** 抽背结果（API 枚举值） */
export type RecitationResult =
  | "fluent"
  | "hesitant"
  | "omitted"
  | "retry_required";

/** 抽背结果中文映射 */
export const RECITATION_RESULT_LABEL: Record<RecitationResult, string> = {
  fluent: "熟练",
  hesitant: "有停顿",
  omitted: "漏词漏句",
  retry_required: "需重背",
};

/** 文章片段类型 */
export type SegmentType =
  | "paragraph"
  | "key_sentence"
  | "vocabulary"
  | "grammar_note";

export const SEGMENT_TYPE_LABEL: Record<SegmentType, string> = {
  paragraph: "段落",
  key_sentence: "关键句",
  vocabulary: "词汇/短语",
  grammar_note: "语法提示",
};

/** 课堂状态 */
export type LessonStatus = "in_progress" | "completed";

/** 文章状态 */
export type ArticleStatus = "draft" | "confirmed";

/** 复习项目状态 */
export type ReviewStatus = "pending" | "completed" | "retry";

/** 复习项目状态中文映射（学生端） */
export const REVIEW_STATUS_LABEL: Record<ReviewStatus, string> = {
  pending: "待完成",
  completed: "已完成",
  retry: "需重背",
};

/** 复习类型 */
export type ReviewType = "cloze" | "recall" | "reorder" | "mixed";

/** 复习类型中文映射（学生端） */
export const REVIEW_TYPE_LABEL: Record<ReviewType, string> = {
  cloze: "挖空填空",
  recall: "无提示复述",
  reorder: "句子排序",
  mixed: "混合复习",
};

/** 抽背建议策略 */
export type SuggestionStrategy =
  | "unchecked_first"
  | "retry_first"
  | "random";

export const SUGGESTION_STRATEGY_LABEL: Record<SuggestionStrategy, string> = {
  unchecked_first: "未检查优先",
  retry_first: "需重背优先",
  random: "随机抽取",
};

/** 机构角色 */
export type InstitutionRole = "institution_admin" | "teacher" | "student";

// ── 分页 ──

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

// ── 实体 ──

export interface Institution {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
}

export interface InstitutionMember {
  id: string;
  institution_id: string;
  user_id: string;
  user_name: string;
  institution_role: InstitutionRole;
  created_at: string;
}

export interface Class {
  id: string;
  institution_id: string;
  name: string;
  grade_label: string;
  teacher_user_id: string;
  student_user_ids: string[];
  max_students: number;
  created_at: string;
  updated_at: string;
}

/** 班级最小信息（学生视角，不暴露其他学生数据） */
export interface ClassMinimal {
  id: string;
  institution_id: string;
  name: string;
  grade_label: string;
  teacher_name: string;
  my_role: "student";
  created_at: string;
}

export interface Article {
  id: string;
  institution_id: string;
  class_id: string;
  title: string;
  body: string;
  source_note: string;
  lesson_date: string;
  teacher_user_id: string;
  status: ArticleStatus;
  segments?: ArticleSegment[];
  created_at: string;
  updated_at: string;
}

export interface ArticleSummary {
  id: string;
  class_id: string;
  title: string;
  body_preview: string;
  source_note: string;
  lesson_date: string;
  status: ArticleStatus;
  created_at: string;
}

export interface ArticleSegment {
  id: string;
  article_id?: string;
  segment_type: SegmentType;
  content: string;
  context_before?: string | null;
  context_after?: string | null;
  sort_order: number;
  ai_generated?: boolean;
  teacher_confirmed?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface Lesson {
  id: string;
  institution_id: string;
  class_id: string;
  article_id: string;
  teacher_user_id: string;
  lesson_date: string;
  status: LessonStatus;
  started_at: string;
  ended_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LessonSummary {
  id: string;
  class_id: string;
  article_id: string;
  article_title: string;
  teacher_user_id: string;
  lesson_date: string;
  status: LessonStatus;
  started_at: string;
  ended_at: string | null;
  created_at: string;
}

export interface RecitationEvidence {
  id: string;
  institution_id: string;
  lesson_id: string;
  student_user_id: string;
  segment_id: string;
  result: RecitationResult;
  teacher_note: string | null;
  recorded_at: string;
}

export interface RecitationEvidenceDetail extends RecitationEvidence {
  student_name?: string;
  segment_content?: string;
  segment_type?: SegmentType;
}

export interface ReviewItem {
  id: string;
  institution_id: string;
  student_user_id: string;
  segment_id: string;
  evidence_id: string;
  review_type: ReviewType;
  status: ReviewStatus;
  due_date: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReviewItemDetail extends ReviewItem {
  segment_content?: string;
  segment_type?: SegmentType;
  evidence_result?: RecitationResult;
  article_title?: string;
  article_id?: string;
}

// ── 课堂扩展类型 ──

export interface StudentLessonStatus {
  student_user_id: string;
  student_name: string;
  checked_count: number;
  total_segments: number;
  last_result: RecitationResult | null;
  needs_retry: boolean;
}

export interface LessonStatusResponse {
  lesson_id: string;
  lesson_status: LessonStatus;
  total_segments: number;
  student_statuses: StudentLessonStatus[];
}

export interface RecitationSuggestion {
  student_user_id: string;
  student_name: string;
  segment_id: string;
  segment_content: string;
  segment_type: SegmentType;
  reason: string;
}

export interface SuggestionResponse {
  suggestions: RecitationSuggestion[];
  strategy: SuggestionStrategy;
  total_remaining: number;
}

// ── 课后简报 ──

export interface ProblemSegment {
  segment_id: string;
  content: string;
  retry_count: number;
}

export interface StudentBriefSummary {
  student_user_id: string;
  student_name: string;
  evidences_recorded: number;
  pending_review_count: number;
  retry_review_count: number;
}

export interface LessonBrief {
  lesson_id: string;
  class_id: string;
  article_title: string;
  lesson_date: string;
  checked_student_count: number;
  unchecked_student_ids: string[];
  total_evidences: number;
  result_distribution: Record<RecitationResult, number>;
  top_problem_segments: ProblemSegment[];
  student_summaries: StudentBriefSummary[];
  parent_draft: string;
  generated_at: string;
}

// ── 请求体 ──

export interface CreateEvidenceRequest {
  student_user_id: string;
  segment_id: string;
  result: RecitationResult;
  teacher_note?: string | null;
}

export interface EndLessonRequest {
  status: "completed";
}

// ── 教师入口页聚合类型 ──

export interface TeacherClassEntry {
  classId: string;
  className: string;
  gradeLabel: string;
  studentCount: number;
  recentArticles: TeacherArticleEntry[];
  activeLesson: TeacherLessonEntry | null;
  lastCompletedLesson: TeacherLessonEntry | null;
}

export interface TeacherArticleEntry {
  id: string;
  title: string;
  lessonDate: string;
  status: ArticleStatus;
}

export interface TeacherLessonEntry {
  lessonId: string;
  articleTitle: string;
  lessonDate: string;
}

export interface TeacherDashboard {
  teacherName: string;
  classes: TeacherClassEntry[];
}
