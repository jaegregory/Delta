import test from "node:test";
import assert from "node:assert/strict";

// ── fetch mock 工具 ──

function mockFetch(status: number, body: unknown) {
  globalThis.fetch = ((_url: string, _init?: RequestInit) =>
    Promise.resolve({
      ok: status >= 200 && status < 300,
      status,
      json: () => Promise.resolve(body),
    })) as typeof globalThis.fetch;
}

function restoreFetch() {
  // @ts-expect-error 清理全局 mock
  delete globalThis.fetch;
}

// ── 枚举中文映射 ──

import {
  RECITATION_RESULT_LABEL,
  SEGMENT_TYPE_LABEL,
  REVIEW_STATUS_LABEL,
  REVIEW_TYPE_LABEL,
} from "../lib/teaching-types";

test("抽背结果枚举全部有中文映射", () => {
  assert.equal(RECITATION_RESULT_LABEL.fluent, "熟练");
  assert.equal(RECITATION_RESULT_LABEL.hesitant, "有停顿");
  assert.equal(RECITATION_RESULT_LABEL.omitted, "漏词漏句");
  assert.equal(RECITATION_RESULT_LABEL.retry_required, "需重背");
});

test("片段类型枚举全部有中文映射", () => {
  assert.equal(SEGMENT_TYPE_LABEL.paragraph, "段落");
  assert.equal(SEGMENT_TYPE_LABEL.key_sentence, "关键句");
  assert.equal(SEGMENT_TYPE_LABEL.vocabulary, "词汇/短语");
  assert.equal(SEGMENT_TYPE_LABEL.grammar_note, "语法提示");
});

test("复习状态枚举全部有中文映射", () => {
  assert.equal(REVIEW_STATUS_LABEL.pending, "待完成");
  assert.equal(REVIEW_STATUS_LABEL.completed, "已完成");
  assert.equal(REVIEW_STATUS_LABEL.retry, "需重背");
});

test("复习类型枚举全部有中文映射", () => {
  assert.equal(REVIEW_TYPE_LABEL.cloze, "挖空填空");
  assert.equal(REVIEW_TYPE_LABEL.recall, "无提示复述");
  assert.equal(REVIEW_TYPE_LABEL.reorder, "句子排序");
  assert.equal(REVIEW_TYPE_LABEL.mixed, "混合复习");
});

// ── API fetch mock 测试 ──

import {
  fetchStudentContext,
  fetchStudentArticles,
  fetchStudentReviews,
  fetchArticleDetail,
  completeStudentReview,
} from "../lib/student-teaching-api";

// /me/context 返回 { memberships, classes } — 对齐 backend get_user_teaching_context

test("fetchStudentContext 成功返回上下文（含 memberships 和 classes）", async (t) => {
  const ctx = {
    memberships: [
      {
        institution_id: "inst-001",
        institution_name: "阳光英语培训中心",
        institution_role: "student",
      },
    ],
    classes: [
      {
        id: "class-001",
        institution_id: "inst-001",
        name: "初二英语A班",
        grade_label: "八年级",
        my_role: "student",
        student_count: 0,
      },
    ],
  };

  mockFetch(200, ctx);
  t.after(restoreFetch);

  const result = await fetchStudentContext();
  assert.equal(result.memberships.length, 1);
  assert.equal(result.memberships[0].institution_role, "student");
  assert.equal(result.classes.length, 1);
  assert.equal(result.classes[0].name, "初二英语A班");
  // 学生端 student_count 恒为 0（backend 设计）
  assert.equal(result.classes[0].student_count, 0);
  // 学生端不暴露 teacher_name（/me/context 不含此字段）
  assert.ok(!("teacher_name" in result.classes[0]));
});

test("fetchStudentContext 无班级返回空 classes 数组", async (t) => {
  mockFetch(200, { memberships: [], classes: [] });
  t.after(restoreFetch);

  const result = await fetchStudentContext();
  assert.equal(result.classes.length, 0);
});

test("fetchStudentContext 失败抛出错误", async (t) => {
  mockFetch(500, { error: "server error" });
  t.after(restoreFetch);

  await assert.rejects(() => fetchStudentContext(), /获取学生上下文失败/);
});

// 文章列表

test("fetchStudentArticles 成功返回文章列表", async (t) => {
  const body = {
    items: [
      {
        id: "a001",
        class_id: "c001",
        title: "Lesson 1",
        body_preview: "Last week...",
        source_note: "新概念",
        lesson_date: "2026-07-26",
        status: "confirmed" as const,
        created_at: "2026-07-25T10:00:00Z",
      },
    ],
    total: 1,
    page: 1,
    page_size: 20,
  };

  mockFetch(200, body);
  t.after(restoreFetch);

  const result = await fetchStudentArticles("c001");
  assert.equal(result.length, 1);
  assert.equal(result[0].title, "Lesson 1");
  assert.equal(result[0].status, "confirmed");
});

// 复习列表

test("fetchStudentReviews 成功返回复习列表", async (t) => {
  const body = {
    items: [
      {
        id: "r001",
        institution_id: "inst-001",
        student_user_id: "s001",
        segment_id: "seg-003",
        segment_content: "I had a very good seat.",
        segment_type: "key_sentence" as const,
        evidence_id: "ev-001",
        evidence_result: "hesitant" as const,
        article_title: "Lesson 1",
        article_id: "a001",
        review_type: "cloze" as const,
        status: "pending" as const,
        due_date: "2026-07-27",
        completed_at: null,
        created_at: "2026-07-26T09:00:00Z",
        updated_at: "2026-07-26T09:00:00Z",
      },
    ],
    total: 1,
    page: 1,
    page_size: 20,
  };

  mockFetch(200, body);
  t.after(restoreFetch);

  const result = await fetchStudentReviews();
  assert.equal(result.length, 1);
  assert.equal(result[0].status, "pending");
  assert.equal(result[0].segment_content, "I had a very good seat.");
});

// 文章详情

test("fetchArticleDetail 成功返回文章及片段", async (t) => {
  const body = {
    id: "a001",
    institution_id: "inst-001",
    class_id: "c001",
    title: "Lesson 1",
    body: "Full text...",
    source_note: "新概念",
    lesson_date: "2026-07-26",
    teacher_user_id: "t001",
    status: "confirmed",
    segments: [
      {
        id: "seg-001",
        article_id: "a001",
        segment_type: "paragraph",
        content: "First paragraph.",
        sort_order: 1,
        ai_generated: false,
        teacher_confirmed: true,
      },
    ],
    created_at: "2026-07-25T10:00:00Z",
    updated_at: "2026-07-25T12:00:00Z",
  };

  mockFetch(200, body);
  t.after(restoreFetch);

  const result = await fetchArticleDetail("a001");
  assert.equal(result.title, "Lesson 1");
  assert.equal(result.segments.length, 1);
});

// 提交复习

test("completeStudentReview 成功提交", async (t) => {
  const updated = {
    id: "r001",
    status: "completed" as const,
    completed_at: "2026-07-27T20:00:00Z",
  };

  mockFetch(200, updated);
  t.after(restoreFetch);

  const result = await completeStudentReview("r001");
  assert.equal(result.status, "completed");
  assert.ok(result.completed_at);
});

test("completeStudentReview 请求体为 {status:'completed'}", async (t) => {
  let capturedBody: string | null = null;

  globalThis.fetch = ((_url: string, init?: RequestInit) => {
    capturedBody = (init?.body as string) ?? null;
    return Promise.resolve({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          id: "r001",
          status: "completed",
          completed_at: "2026-07-27T20:00:00Z",
        }),
    });
  }) as typeof globalThis.fetch;

  t.after(restoreFetch);

  await completeStudentReview("r001");
  assert.ok(capturedBody);
  const parsed = JSON.parse(capturedBody!);
  assert.equal(parsed.status, "completed");
});

test("completeStudentReview 失败抛出错误", async (t) => {
  mockFetch(500, { error: "server error" });
  t.after(restoreFetch);

  await assert.rejects(() => completeStudentReview("r001"), /提交复习失败/);
});

// ── 工具函数测试 ──

import {
  filterReviewsByStatus,
  countReviewsByStatus,
} from "../lib/student-teaching-api";
import type { ReviewItemDetail } from "../lib/teaching-types";

const sampleReviews: ReviewItemDetail[] = [
  {
    id: "r1", institution_id: "i1", student_user_id: "s1", segment_id: "sg1",
    evidence_id: "e1", review_type: "cloze", status: "pending",
    due_date: "2026-07-27", completed_at: null,
    created_at: "2026-07-26", updated_at: "2026-07-26",
    segment_content: "test", segment_type: "key_sentence",
    evidence_result: "hesitant", article_title: "T1", article_id: "a1",
  },
  {
    id: "r2", institution_id: "i1", student_user_id: "s1", segment_id: "sg2",
    evidence_id: "e2", review_type: "recall", status: "completed",
    due_date: "2026-07-27", completed_at: "2026-07-27T19:00:00Z",
    created_at: "2026-07-26", updated_at: "2026-07-26",
    segment_content: "test2", segment_type: "vocabulary",
    evidence_result: "fluent", article_title: "T1", article_id: "a1",
  },
  {
    id: "r3", institution_id: "i1", student_user_id: "s1", segment_id: "sg3",
    evidence_id: "e3", review_type: "cloze", status: "retry",
    due_date: "2026-07-28", completed_at: null,
    created_at: "2026-07-26", updated_at: "2026-07-26",
    segment_content: "test3", segment_type: "key_sentence",
    evidence_result: "retry_required", article_title: "T1", article_id: "a1",
  },
];

test("filterReviewsByStatus 全部筛选", () => {
  assert.equal(filterReviewsByStatus(sampleReviews, "all").length, 3);
});

test("filterReviewsByStatus pending 筛选", () => {
  const result = filterReviewsByStatus(sampleReviews, "pending");
  assert.equal(result.length, 1);
  assert.equal(result[0].status, "pending");
});

test("filterReviewsByStatus completed 筛选", () => {
  const result = filterReviewsByStatus(sampleReviews, "completed");
  assert.equal(result.length, 1);
  assert.equal(result[0].status, "completed");
});

test("filterReviewsByStatus retry 筛选", () => {
  const result = filterReviewsByStatus(sampleReviews, "retry");
  assert.equal(result.length, 1);
  assert.equal(result[0].status, "retry");
});

test("countReviewsByStatus 正确计数", () => {
  const counts = countReviewsByStatus(sampleReviews);
  assert.equal(counts.pending, 1);
  assert.equal(counts.completed, 1);
  assert.equal(counts.retry, 1);
  assert.equal(counts.pending + counts.completed + counts.retry, 3);
});
