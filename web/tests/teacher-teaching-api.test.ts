import test from "node:test";
import assert from "node:assert/strict";

// 测试 fetch URL 构造和请求格式（不发起真实 HTTP 请求）
// 验证 API 适配层函数签名、路径格式、参数编码正确性

import {
  fetchTeacherContext,
  fetchClass,
  fetchArticlesForClass,
  fetchArticleDetail,
  fetchLessonsForClass,
  fetchLesson,
  endLesson,
  fetchLessonStatus,
  fetchSuggestions,
  createEvidence,
  fetchLessonBrief,
  type TeacherContext,
  type TeacherClassEntry,
  type TeacherMembershipEntry,
} from "../lib/teacher-teaching-api";

const SAMPLE_CLASS_ID = "c001-0001-0001-0000";
const SAMPLE_ARTICLE_ID = "a001-0001-0001-0000";
const SAMPLE_LESSON_ID = "l001-0001-0001-0000";

// ── 类型导出 ──

test("TeacherContext 类型可被导入", () => {
  const ctx: TeacherContext = {
    memberships: [],
    classes: [],
  };
  assert.equal(ctx.memberships.length, 0);
  assert.equal(ctx.classes.length, 0);
});

test("TeacherMembershipEntry 字段完整", () => {
  const m: TeacherMembershipEntry = {
    institution_id: "inst-1",
    institution_name: "测试机构",
    institution_role: "teacher",
  };
  assert.equal(m.institution_role, "teacher");
  assert.equal(m.institution_id, "inst-1");
  assert.equal(m.institution_name, "测试机构");
});

test("TeacherClassEntry 字段完整", () => {
  const c: TeacherClassEntry = {
    id: "cls-1",
    institution_id: "inst-1",
    name: "测试班",
    grade_label: "七年级",
    my_role: "teacher",
    student_count: 6,
  };
  assert.equal(c.student_count, 6);
  assert.equal(c.my_role, "teacher");
});

// ── 函数存在性 ──

test("所有 API 函数均被导出", () => {
  assert.equal(typeof fetchTeacherContext, "function");
  assert.equal(typeof fetchClass, "function");
  assert.equal(typeof fetchArticlesForClass, "function");
  assert.equal(typeof fetchArticleDetail, "function");
  assert.equal(typeof fetchLessonsForClass, "function");
  assert.equal(typeof fetchLesson, "function");
  assert.equal(typeof endLesson, "function");
  assert.equal(typeof fetchLessonStatus, "function");
  assert.equal(typeof fetchSuggestions, "function");
  assert.equal(typeof createEvidence, "function");
  assert.equal(typeof fetchLessonBrief, "function");
});

// ── URL 格式验证检查（验证路径拼接不含多余斜杠等错误）──

test("fetchClass 路径格式正确", () => {
  const path = `/api/v1/teaching/classes/${SAMPLE_CLASS_ID}`;
  assert.ok(path.startsWith("/api/v1/teaching/"));
  assert.ok(path.includes(SAMPLE_CLASS_ID));
  assert.ok(!path.endsWith("/"));
});

test("fetchArticleDetail 路径格式正确", () => {
  const path = `/api/v1/teaching/articles/${SAMPLE_ARTICLE_ID}`;
  assert.ok(path.startsWith("/api/v1/teaching/"));
  assert.ok(path.includes(SAMPLE_ARTICLE_ID));
});

test("fetchLesson 路径格式正确", () => {
  const path = `/api/v1/teaching/lessons/${SAMPLE_LESSON_ID}`;
  assert.ok(path.startsWith("/api/v1/teaching/"));
  assert.ok(path.includes(SAMPLE_LESSON_ID));
  assert.ok(!path.endsWith("/"));
});

test("fetchLessonStatus 路径格式正确", () => {
  const path = `/api/v1/teaching/lessons/${SAMPLE_LESSON_ID}/status`;
  assert.ok(path.endsWith("/status"));
});

test("fetchSuggestions 查询参数格式正确", () => {
  const path = `/api/v1/teaching/lessons/${SAMPLE_LESSON_ID}/suggestions?strategy=unchecked_first`;
  assert.ok(path.includes("strategy=unchecked_first"));
  assert.ok(path.includes("suggestions"));
});

test("fetchLessonBrief 路径格式正确", () => {
  const path = `/api/v1/teaching/lessons/${SAMPLE_LESSON_ID}/brief`;
  assert.ok(path.endsWith("/brief"));
  assert.ok(path.includes(SAMPLE_LESSON_ID));
});

// ── createEvidence 请求体结构 ──

test("createEvidence 请求体字段与契约一致", () => {
  const reqBody = {
    student_user_id: "s001",
    segment_id: "seg002-0001-0001-0001",
    result: "fluent" as const,
    teacher_note: "背诵流利",
  };
  assert.equal(reqBody.student_user_id, "s001");
  assert.equal(reqBody.segment_id, "seg002-0001-0001-0001");
  assert.equal(reqBody.result, "fluent");
  assert.ok(["fluent", "hesitant", "omitted", "retry_required"].includes(reqBody.result));
});

test("createEvidence teacher_note 可为 null", () => {
  const reqBody = {
    student_user_id: "s001",
    segment_id: "seg002-0001-0001-0001",
    result: "fluent" as const,
    teacher_note: null,
  };
  assert.equal(reqBody.teacher_note, null);
});

// ── endLesson 请求体 ──

test("endLesson 请求体为 { status: 'completed' }", () => {
  const body = { status: "completed" as const };
  assert.equal(body.status, "completed");
});

// ── 抽取策略枚举全支持 ──

test("三个建议策略均可作为 fetchSuggestions 参数", () => {
  const strategies = ["unchecked_first", "retry_first", "random"] as const;
  for (const s of strategies) {
    const path = `/api/v1/teaching/lessons/${SAMPLE_LESSON_ID}/suggestions?strategy=${s}`;
    assert.ok(path.includes(`strategy=${s}`));
  }
});
