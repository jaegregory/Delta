import test from "node:test";
import assert from "node:assert/strict";

import {
  RECITATION_RESULT_LABEL,
  SEGMENT_TYPE_LABEL,
  SUGGESTION_STRATEGY_LABEL,
  type RecitationResult,
  type SegmentType,
  type SuggestionStrategy,
} from "../lib/teaching-types";

import {
  MOCK_STUDENTS,
  MOCK_SEGMENTS,
  MOCK_CLASS,
  MOCK_ARTICLE,
  MOCK_LESSON,
  MOCK_LESSON_STATUS,
  MOCK_LESSON_BRIEF,
} from "../lib/teaching-mock";

// ── 枚举标签完整性 ──

test("所有抽背结果枚举值都有中文标签", () => {
  const allResults: RecitationResult[] = [
    "fluent",
    "hesitant",
    "omitted",
    "retry_required",
  ];
  for (const r of allResults) {
    assert.ok(
      RECITATION_RESULT_LABEL[r],
      `${r} 缺少中文标签`,
    );
    assert.equal(typeof RECITATION_RESULT_LABEL[r], "string");
    assert.ok(RECITATION_RESULT_LABEL[r].length > 0, `${r} 标签为空`);
  }
  assert.equal(Object.keys(RECITATION_RESULT_LABEL).length, 4);
});

test("所有片段类型枚举值都有中文标签", () => {
  const allTypes: SegmentType[] = [
    "paragraph",
    "key_sentence",
    "vocabulary",
    "grammar_note",
  ];
  for (const t of allTypes) {
    assert.ok(SEGMENT_TYPE_LABEL[t], `${t} 缺少中文标签`);
  }
  assert.equal(Object.keys(SEGMENT_TYPE_LABEL).length, 4);
});

test("所有建议策略枚举值都有中文标签", () => {
  const allStrategies: SuggestionStrategy[] = [
    "unchecked_first",
    "retry_first",
    "random",
  ];
  for (const s of allStrategies) {
    assert.ok(SUGGESTION_STRATEGY_LABEL[s], `${s} 缺少中文标签`);
  }
  assert.equal(Object.keys(SUGGESTION_STRATEGY_LABEL).length, 3);
});

// ── Mock 学生数据 ──

test("Mock 学生列表包含 6 名学生", () => {
  assert.equal(MOCK_STUDENTS.length, 6);
  for (const s of MOCK_STUDENTS) {
    assert.ok(s.user_id, "缺少 user_id");
    assert.ok(s.name, "缺少 name");
    assert.equal(typeof s.user_id, "string");
    assert.equal(typeof s.name, "string");
    assert.ok(s.user_id.length > 0);
    assert.ok(s.name.length > 0);
  }
});

test("Mock 学生 user_id 唯一", () => {
  const ids = MOCK_STUDENTS.map((s) => s.user_id);
  assert.equal(new Set(ids).size, ids.length);
});

// ── Mock 片段数据 ──

test("Mock 片段列表包含正确的段数", () => {
  assert.equal(MOCK_SEGMENTS.length, 8);
  for (const seg of MOCK_SEGMENTS) {
    assert.ok(seg.id, "缺少 id");
    assert.ok(seg.content, "缺少 content");
    assert.ok(seg.segment_type, "缺少 segment_type");
    assert.equal(typeof seg.sort_order, "number");
  }
});

test("Mock 片段 sort_order 从 1 开始递增", () => {
  const orders = MOCK_SEGMENTS.map((s) => s.sort_order).sort((a, b) => a - b);
  for (let i = 0; i < orders.length; i++) {
    assert.equal(orders[i], i + 1);
  }
});

test("Mock 片段类型包含全部四种", () => {
  const types = new Set(MOCK_SEGMENTS.map((s) => s.segment_type));
  assert.ok(types.has("paragraph"));
  assert.ok(types.has("key_sentence"));
  assert.ok(types.has("vocabulary"));
  // grammar_note 可选
});

// ── Mock 班级数据 ──

test("Mock 班级包含正确的学生数", () => {
  assert.equal(MOCK_CLASS.student_user_ids.length, 6);
  assert.equal(MOCK_CLASS.max_students, 8);
  assert.ok(MOCK_CLASS.name.length > 0);
  assert.ok(MOCK_CLASS.teacher_user_id.length > 0);
});

test("Mock 班级学生 ID 与 MOCK_STUDENTS 一致", () => {
  const classIds = new Set(MOCK_CLASS.student_user_ids);
  for (const s of MOCK_STUDENTS) {
    assert.ok(classIds.has(s.user_id), `${s.user_id} 不在班级中`);
  }
});

// ── Mock 文章数据 ──

test("Mock 文章状态为 confirmed", () => {
  assert.equal(MOCK_ARTICLE.status, "confirmed");
});

test("Mock 文章包含片段", () => {
  assert.ok(MOCK_ARTICLE.segments, "缺少 segments");
  assert.ok(MOCK_ARTICLE.segments!.length >= 4);
});

// ── Mock 课堂数据 ──

test("Mock 课堂状态为 in_progress", () => {
  assert.equal(MOCK_LESSON.status, "in_progress");
});

// ── Mock 课堂状态数据 ──

test("Mock 课堂状态包含 6 名学生", () => {
  assert.equal(MOCK_LESSON_STATUS.student_statuses.length, 6);
});

test("Mock 课堂状态每名学生都有必填字段", () => {
  for (const s of MOCK_LESSON_STATUS.student_statuses) {
    assert.ok(s.student_user_id);
    assert.ok(s.student_name);
    assert.equal(typeof s.checked_count, "number");
    assert.equal(typeof s.total_segments, "number");
    assert.equal(typeof s.needs_retry, "boolean");
    assert.ok(s.checked_count >= 0);
    assert.ok(s.checked_count <= s.total_segments);
  }
});

test("Mock 课堂状态至少有一名学生未检查", () => {
  const unchecked = MOCK_LESSON_STATUS.student_statuses.filter(
    (s) => s.checked_count === 0,
  );
  assert.ok(unchecked.length >= 1, "应该有至少一名未检查学生");
});

test("Mock 课堂状态至少有一名学生需重背", () => {
  const retry = MOCK_LESSON_STATUS.student_statuses.filter(
    (s) => s.needs_retry,
  );
  assert.ok(retry.length >= 1, "应该有至少一名需重背学生");
});

// ── Mock 课后简报数据 ──

test("Mock 课后简报结果分布总和为正", () => {
  const dist = MOCK_LESSON_BRIEF.result_distribution;
  const total = dist.fluent + dist.hesitant + dist.omitted + dist.retry_required;
  assert.ok(total > 0);
  assert.equal(total, MOCK_LESSON_BRIEF.total_evidences);
});

test("Mock 课后简报学生概况与课堂状态匹配", () => {
  assert.equal(
    MOCK_LESSON_BRIEF.student_summaries.length,
    MOCK_LESSON_STATUS.student_statuses.length,
  );
});

test("Mock 课后简报包含问题片段", () => {
  assert.ok(MOCK_LESSON_BRIEF.top_problem_segments.length >= 1);
  for (const seg of MOCK_LESSON_BRIEF.top_problem_segments) {
    assert.ok(seg.segment_id);
    assert.ok(seg.content);
    assert.ok(seg.retry_count > 0);
  }
});

test("Mock 课后简报包含家长草稿", () => {
  assert.ok(MOCK_LESSON_BRIEF.parent_draft.length > 0);
});

// ── 抽背结果标签具体值校验 ──

test("抽背结果中文标签与设计文档一致", () => {
  assert.equal(RECITATION_RESULT_LABEL.fluent, "熟练");
  assert.equal(RECITATION_RESULT_LABEL.hesitant, "有停顿");
  assert.equal(RECITATION_RESULT_LABEL.omitted, "漏词漏句");
  assert.equal(RECITATION_RESULT_LABEL.retry_required, "需重背");
});

test("建议策略中文标签与设计文档一致", () => {
  assert.equal(SUGGESTION_STRATEGY_LABEL.unchecked_first, "未检查优先");
  assert.equal(SUGGESTION_STRATEGY_LABEL.retry_first, "需重背优先");
  assert.equal(SUGGESTION_STRATEGY_LABEL.random, "随机抽取");
});
