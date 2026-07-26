// Delta K12 学生端真实教学 API 适配层。
// 学生只能通过后端按当前登录身份筛选后的上下文、文章和复习数据。

import { apiFetch } from "./api";
import type {
  Article,
  ArticleSummary,
  PaginatedResponse,
  ReviewItemDetail,
} from "./teaching-types";

const BASE = "/api/v1/teaching";

export interface StudentContextClass {
  id: string;
  institution_id: string;
  name: string;
  grade_label: string;
  my_role: "student";
  student_count: number;
}

export interface StudentContextMembership {
  institution_id: string;
  institution_name: string;
  institution_role: "student";
}

export interface StudentTeachingContext {
  memberships: StudentContextMembership[];
  classes: StudentContextClass[];
}

async function requireJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`${BASE}${path}`, init);
  if (!response.ok) {
    throw new Error(`教学数据请求失败 (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export function fetchStudentContext(): Promise<StudentTeachingContext> {
  return requireJson<StudentTeachingContext>("/me/context");
}

export async function fetchStudentArticles(classId: string): Promise<ArticleSummary[]> {
  const data = await requireJson<PaginatedResponse<ArticleSummary>>(
    `/classes/${encodeURIComponent(classId)}/articles?page=1&page_size=50`,
  );
  return data.items;
}

export function fetchStudentArticle(articleId: string): Promise<Article> {
  return requireJson<Article>(`/articles/${encodeURIComponent(articleId)}`);
}

export async function fetchStudentReviews(): Promise<ReviewItemDetail[]> {
  const data = await requireJson<PaginatedResponse<ReviewItemDetail>>(
    "/students/me/reviews?page=1&page_size=200",
  );
  return data.items;
}

export function completeStudentReview(reviewId: string): Promise<ReviewItemDetail> {
  return requireJson<ReviewItemDetail>(`/reviews/${encodeURIComponent(reviewId)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: "completed" }),
  });
}
