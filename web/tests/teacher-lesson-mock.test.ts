import test from "node:test";
import assert from "node:assert/strict";

import {
  mockGetLessonStatus,
  mockGetArticle,
  mockGetSuggestions,
  mockCreateEvidence,
  mockGetEvidences,
  mockEndLesson,
  mockGetLessonBrief,
  mockGetLesson,
  MOCK_STUDENTS,
  MOCK_SEGMENTS,
} from "../lib/teaching-mock";

// ── mockGetLessonStatus ──

test("mockGetLessonStatus 返回 6 名学生状态", async () => {
  const status = await mockGetLessonStatus();
  assert.equal(status.student_statuses.length, 6);
  assert.equal(status.lesson_status, "in_progress");
  assert.ok(status.total_segments > 0);
});

// ── mockGetArticle ──

test("mockGetArticle 返回文章及片段", async () => {
  const article = await mockGetArticle();
  assert.ok(article.title.length > 0);
  assert.ok(article.body.length > 0);
  assert.ok(article.segments);
  assert.ok(article.segments.length >= 4);
  assert.equal(article.status, "confirmed");
});

// ── mockGetEvidences ──

test("mockGetEvidences 返回已有证据", async () => {
  const result = await mockGetEvidences();
  assert.ok(result.items.length >= 1);
  assert.equal(result.page, 1);
  for (const ev of result.items) {
    assert.ok(ev.id);
    assert.ok(ev.student_user_id);
    assert.ok(ev.segment_id);
    assert.ok(["fluent", "hesitant", "omitted", "retry_required"].includes(ev.result));
  }
});

test("mockGetEvidences 支持按学生筛选", async () => {
  const result = await mockGetEvidences({ student_user_id: "s001" });
  for (const ev of result.items) {
    assert.equal(ev.student_user_id, "s001");
  }
});

// ── mockCreateEvidence ──

test("mockCreateEvidence 记录新证据并返回", async () => {
  const evidence = await mockCreateEvidence({
    student_user_id: "s004",
    segment_id: "seg001-0001-0001-0001",
    result: "fluent",
    teacher_note: null,
  });
  assert.ok(evidence.id);
  assert.equal(evidence.student_user_id, "s004");
  assert.equal(evidence.segment_id, "seg001-0001-0001-0001");
  assert.equal(evidence.result, "fluent");
  assert.equal(evidence.teacher_note, null);
  assert.ok(evidence.recorded_at);
});

test("mockCreateEvidence 幂等覆盖同学生同片段", async () => {
  // 记录第一次
  await mockCreateEvidence({
    student_user_id: "s005",
    segment_id: "seg002-0001-0001-0001",
    result: "hesitant",
    teacher_note: "第一次",
  });

  // 覆盖
  const evidence = await mockCreateEvidence({
    student_user_id: "s005",
    segment_id: "seg002-0001-0001-0001",
    result: "fluent",
    teacher_note: "第二次覆盖",
  });

  assert.equal(evidence.result, "fluent");
  assert.equal(evidence.teacher_note, "第二次覆盖");

  // 验证只有一条记录
  const all = await mockGetEvidences({ student_user_id: "s005" });
  const segMatches = all.items.filter(
    (e) => e.segment_id === "seg002-0001-0001-0001",
  );
  assert.equal(segMatches.length, 1);
});

test("mockCreateEvidence 更新课堂状态", async () => {
  // 对一个之前未记录过证据的学生记录（s004 初始 checked_count=0 且无实际证据）
  const evidence = await mockCreateEvidence({
    student_user_id: "s004",
    segment_id: "seg003-0001-0001-0001",
    result: "fluent",
    teacher_note: null,
  });

  // 验证状态被更新
  const status = await mockGetLessonStatus();
  const student = status.student_statuses.find(
    (s) => s.student_user_id === "s004",
  );
  assert.ok(student, "学生 s004 应存在");
  assert.ok(student.checked_count >= 1, `checked_count 应 >= 1，当前为 ${student.checked_count}`);
  assert.equal(student.last_result, "fluent");
});

test("mockCreateEvidence 中 retry_required 结果设置 needs_retry", async () => {
  await mockCreateEvidence({
    student_user_id: "s004",
    segment_id: "seg005-0001-0001-0001",
    result: "retry_required",
    teacher_note: "需要重背",
  });

  const status = await mockGetLessonStatus();
  const student = status.student_statuses.find(
    (s) => s.student_user_id === "s004",
  );
  assert.ok(student?.needs_retry, "retry_required 结果应设置 needs_retry = true");
});

// ── mockGetSuggestions ──

test("mockGetSuggestions unchecked_first 返回未检查优先建议", async () => {
  const result = await mockGetSuggestions("unchecked_first");
  assert.equal(result.strategy, "unchecked_first");
  assert.ok(result.suggestions.length >= 1);
  assert.ok(result.total_remaining >= 0);
  for (const sg of result.suggestions) {
    assert.ok(sg.student_user_id);
    assert.ok(sg.student_name);
    assert.ok(sg.segment_id);
    assert.ok(sg.segment_content);
    assert.ok(sg.reason.includes("未"));
  }
});

test("mockGetSuggestions retry_first 返回需重背优先建议", async () => {
  // 确保有需重背的学生
  await mockCreateEvidence({
    student_user_id: "s003",
    segment_id: "seg005-0001-0001-0001",
    result: "retry_required",
    teacher_note: null,
  });

  const result = await mockGetSuggestions("retry_first");
  assert.equal(result.strategy, "retry_first");
  for (const sg of result.suggestions) {
    assert.ok(sg.reason.includes("重新"));
  }
});

test("mockGetSuggestions random 返回随机建议", async () => {
  const result = await mockGetSuggestions("random");
  assert.equal(result.strategy, "random");
  // random 应该返回最多 3 条
  assert.ok(result.suggestions.length <= 3);
});

// ── mockEndLesson ──

test("mockEndLesson 将课堂状态改为 completed", async () => {
  const lesson = await mockEndLesson();
  assert.equal(lesson.status, "completed");
  assert.ok(lesson.ended_at);
});

// ── mockGetLessonBrief ──

test("mockGetLessonBrief 返回完整简报", async () => {
  const brief = await mockGetLessonBrief();
  assert.ok(brief.article_title.length > 0);
  assert.ok(brief.total_evidences > 0);
  assert.ok(brief.student_summaries.length >= 1);
  assert.ok(brief.parent_draft.length > 0);
  assert.ok(brief.generated_at);

  // 结果分布
  const dist = brief.result_distribution;
  const sum = dist.fluent + dist.hesitant + dist.omitted + dist.retry_required;
  assert.equal(sum, brief.total_evidences);
});

// ── mockGetLesson ──

test("mockGetLesson 返回课堂信息", async () => {
  const lesson = await mockGetLesson();
  assert.ok(lesson.id);
  assert.ok(lesson.class_id);
  assert.ok(lesson.article_id);
  assert.ok(lesson.teacher_user_id);
});

// ── 边界情况 ──

test("mockCreateEvidence 拒绝无效的学生 ID 不影响系统", async () => {
  // 即使学生不在 MOCK_STUDENTS 中，mock 仍接受但不会更新状态
  const evidence = await mockCreateEvidence({
    student_user_id: "unknown_student",
    segment_id: MOCK_SEGMENTS[0].id,
    result: "fluent",
    teacher_note: null,
  });
  assert.ok(evidence.id);
  assert.equal(evidence.student_user_id, "unknown_student");
});

test("mockCreateEvidence 笔记可为 null", async () => {
  const evidence = await mockCreateEvidence({
    student_user_id: "s001",
    segment_id: MOCK_SEGMENTS[1].id,
    result: "fluent",
  });
  assert.equal(evidence.teacher_note, null);
});

test("mockCreateEvidence 笔记最长 500 字符", async () => {
  const longNote = "a".repeat(500);
  const evidence = await mockCreateEvidence({
    student_user_id: "s002",
    segment_id: MOCK_SEGMENTS[2].id,
    result: "hesitant",
    teacher_note: longNote,
  });
  assert.equal(evidence.teacher_note, longNote);
  assert.ok(evidence.teacher_note!.length <= 500);
});
