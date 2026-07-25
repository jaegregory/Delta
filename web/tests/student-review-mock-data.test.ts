import test from "node:test";
import assert from "node:assert/strict";

import {
  mockConfirmedArticle,
  mockSegments,
  mockReviewItems,
  mockEvidences,
  mockArticleSummaries,
  mockClassMinimal,
  filterReviewsByStatus,
  countReviewsByStatus,
  generateCloze,
  submitReviewComplete,
} from "../lib/teaching-mock-data";
import {
  RECITATION_RESULT_LABEL,
  SEGMENT_TYPE_LABEL,
  REVIEW_STATUS_LABEL,
  REVIEW_TYPE_LABEL,
} from "../lib/teaching-types";

// --- Mock 数据结构完整性 ---

test("班级最小信息不暴露其他学生数据", () => {
  assert.equal(mockClassMinimal.my_role, "student");
  assert.ok(mockClassMinimal.teacher_name);
  // ClassMinimal 不应有 student_user_ids 字段
  assert.ok(!("student_user_ids" in mockClassMinimal));
});

test("文章摘要列表仅包含已确认文章", () => {
  for (const article of mockArticleSummaries) {
    assert.equal(article.status, "confirmed");
  }
});

test("已确认文章包含完整字段", () => {
  assert.equal(mockConfirmedArticle.status, "confirmed");
  assert.ok(mockConfirmedArticle.body.length > 0);
  assert.ok(mockConfirmedArticle.title.length > 0);
  assert.ok(mockConfirmedArticle.source_note.length > 0);
  assert.ok(mockConfirmedArticle.lesson_date.length > 0);
});

test("所有片段属于同一篇文章", () => {
  for (const seg of mockSegments) {
    assert.equal(seg.article_id, mockConfirmedArticle.id);
  }
});

test("所有片段 teacher_confirmed 为 true", () => {
  for (const seg of mockSegments) {
    assert.equal(seg.teacher_confirmed, true);
  }
});

test("片段包含四种类型", () => {
  const types = new Set(mockSegments.map((s) => s.segment_type));
  assert.ok(types.has("paragraph"));
  assert.ok(types.has("key_sentence"));
  assert.ok(types.has("vocabulary"));
  assert.ok(types.has("grammar_note"));
});

test("所有抽背证据属于同一学生", () => {
  for (const ev of mockEvidences) {
    assert.equal(ev.student_user_id, "s001");
  }
});

test("抽背证据 result 均为合法枚举值", () => {
  const validResults = ["fluent", "hesitant", "omitted", "retry_required"];
  for (const ev of mockEvidences) {
    assert.ok(validResults.includes(ev.result));
  }
});

test("复习项目包含展示所需所有字段", () => {
  for (const item of mockReviewItems) {
    assert.ok(item.id);
    assert.ok(item.segment_content);
    assert.ok(item.segment_type);
    assert.ok(item.evidence_result);
    assert.ok(item.article_title);
    assert.ok(item.review_type);
    assert.ok(item.status);
    assert.ok(item.due_date);
  }
});

test("复习项目 status 为合法枚举值", () => {
  const validStatuses = ["pending", "completed", "retry"];
  for (const item of mockReviewItems) {
    assert.ok(validStatuses.includes(item.status));
  }
});

test("复习项目 review_type 为合法枚举值", () => {
  const validTypes = ["cloze", "recall", "reorder", "mixed"];
  for (const item of mockReviewItems) {
    assert.ok(validTypes.includes(item.review_type));
  }
});

// --- 展示层中文化映射 ---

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

// --- 辅助函数 ---

test("generateCloze 生成挖空内容", () => {
  const result = generateCloze("I had a very good seat");
  assert.ok(result.includes("____"));
  // 原词数量不变（只是替换一个词为 ____）
  const originalWords = "I had a very good seat".split(" ");
  const resultWords = result.split(" ");
  assert.equal(originalWords.length, resultWords.length);
});

test("generateCloze 短文本不崩溃", () => {
  const result = generateCloze("theatre");
  assert.ok(result.length > 0);
});

test("filterReviewsByStatus 正确筛选", () => {
  const pending = filterReviewsByStatus(mockReviewItems, "pending");
  const completed = filterReviewsByStatus(mockReviewItems, "completed");
  const retry = filterReviewsByStatus(mockReviewItems, "retry");
  const all = filterReviewsByStatus(mockReviewItems, "all");

  for (const item of pending) {
    assert.equal(item.status, "pending");
  }
  for (const item of completed) {
    assert.equal(item.status, "completed");
  }
  for (const item of retry) {
    assert.equal(item.status, "retry");
  }
  assert.equal(all.length, mockReviewItems.length);
});

test("countReviewsByStatus 正确计数", () => {
  const counts = countReviewsByStatus(mockReviewItems);
  assert.equal(
    counts.pending + counts.completed + counts.retry,
    mockReviewItems.length,
  );
  assert.equal(
    counts.pending,
    mockReviewItems.filter((i) => i.status === "pending").length,
  );
  assert.equal(
    counts.completed,
    mockReviewItems.filter((i) => i.status === "completed").length,
  );
  assert.equal(
    counts.retry,
    mockReviewItems.filter((i) => i.status === "retry").length,
  );
});

test("submitReviewComplete 将状态改为 completed 并设置完成时间", () => {
  const items = [
    {
      ...mockReviewItems[0],
      id: "test-review",
      status: "pending" as const,
      completed_at: null,
    },
  ];
  const updated = submitReviewComplete(items, "test-review");
  assert.equal(updated[0].status, "completed");
  assert.ok(updated[0].completed_at);
  // 不存在的 ID 不改变数据
  const unchanged = submitReviewComplete(items, "nonexistent");
  assert.equal(unchanged[0].status, "pending");
  assert.equal(unchanged[0].completed_at, null);
});
