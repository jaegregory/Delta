// Delta K12 学生端教学 API 客户端
// 沿用现有 cookie/session 认证，不暴露 token
// 函数命名与 backend deeptutor/api/routers/teaching.py 实际端点对齐

import { apiUrl, apiFetch } from "./api";
import type {
  Article,
  ArticleSummary,
  ArticleSegment,
  ReviewItemDetail,
  ReviewStatus,
  PaginatedResponse,
} from "./teaching-types";

// ── /me/context 响应（对齐 backend get_user_teaching_context）──

export interface StudentMembershipEntry {
  institution_id: string;
  institution_name: string;
  institution_role: string;
}

export interface StudentClassEntry {
  id: string;
  institution_id: string;
  name: string;
  grade_label: string;
  my_role: string;
  student_count: number; // 学生端恒为 0，防推断同班人数
}

export interface StudentContext {
  memberships: StudentMembershipEntry[];
  classes: StudentClassEntry[];
}

/** 兼容早期页面和测试的类型名称，结构与 StudentContext 完全一致。 */
export type StudentTeachingContext = StudentContext;
export type StudentContextClass = StudentClassEntry;
export type StudentContextMembership = StudentMembershipEntry;

// ── API 函数 ──

/** GET /teaching/me/context — 获取当前学生可见的机构与班级摘要 */
export async function fetchStudentContext(): Promise<StudentContext> {
  const res = await apiFetch(apiUrl("/api/v1/teaching/me/context"));
  if (!res.ok) throw new Error(`获取学生上下文失败: ${res.status}`);
  return res.json();
}

/** GET /teaching/classes/{classId}/articles?status=confirmed */
export async function fetchStudentArticles(
  classId: string,
): Promise<ArticleSummary[]> {
  const res = await apiFetch(
    apiUrl(
      `/api/v1/teaching/classes/${encodeURIComponent(classId)}/articles?status=confirmed`,
    ),
  );
  if (!res.ok) throw new Error(`获取文章列表失败: ${res.status}`);
  const data: PaginatedResponse<ArticleSummary> = await res.json();
  return data.items;
}

/** GET /teaching/articles/{articleId} — 文章详情（含分段） */
export async function fetchArticleDetail(
  articleId: string,
): Promise<Article & { segments: ArticleSegment[] }> {
  const res = await apiFetch(
    apiUrl(`/api/v1/teaching/articles/${encodeURIComponent(articleId)}`),
  );
  if (!res.ok) throw new Error(`获取文章详情失败: ${res.status}`);
  return res.json();
}

/** 兼容旧页面调用名；实际仍请求学生可见的文章详情接口。 */
export const fetchStudentArticle = fetchArticleDetail;

/** GET /teaching/students/me/reviews — 当前学生复习列表 */
export async function fetchStudentReviews(): Promise<ReviewItemDetail[]> {
  const res = await apiFetch(
    apiUrl("/api/v1/teaching/students/me/reviews"),
  );
  if (!res.ok) throw new Error(`获取复习列表失败: ${res.status}`);
  const data: PaginatedResponse<ReviewItemDetail> = await res.json();
  return data.items;
}

/** PUT /teaching/reviews/{reviewId} — 提交复习完成 */
export async function completeStudentReview(
  reviewId: string,
): Promise<ReviewItemDetail> {
  const res = await apiFetch(
    apiUrl(`/api/v1/teaching/reviews/${encodeURIComponent(reviewId)}`),
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: "completed" }),
    },
  );
  if (!res.ok) throw new Error(`提交复习失败: ${res.status}`);
  return res.json();
}

// ── 运行时工具函数 ──

export function filterReviewsByStatus(
  items: ReviewItemDetail[],
  status: ReviewStatus | "all",
): ReviewItemDetail[] {
  if (status === "all") return items;
  return items.filter((item) => item.status === status);
}

export function countReviewsByStatus(
  items: ReviewItemDetail[],
): Record<ReviewStatus, number> {
  return {
    pending: items.filter((i) => i.status === "pending").length,
    completed: items.filter((i) => i.status === "completed").length,
    retry: items.filter((i) => i.status === "retry").length,
  };
}
