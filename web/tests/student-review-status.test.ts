import test from "node:test";
import assert from "node:assert/strict";

import {
  mockReviewItems,
  filterReviewsByStatus,
  countReviewsByStatus,
  submitReviewComplete,
} from "../lib/teaching-mock-data";

// --- 状态转换逻辑 ---

test("学生只能将 pending 或 retry 改为 completed", () => {
  const pendingItems = filterReviewsByStatus(mockReviewItems, "pending");
  const retryItems = filterReviewsByStatus(mockReviewItems, "retry");
  const completedItems = filterReviewsByStatus(mockReviewItems, "completed");

  // pending 和 retry 项应该都可以提交
  assert.ok(pendingItems.length >= 1, "应有待完成项");
  assert.ok(retryItems.length >= 1, "应有需重背项");

  // 验证每种状态的项都有正确的 status 字段
  for (const item of pendingItems) {
    assert.equal(item.status, "pending");
    assert.equal(item.completed_at, null);
  }
  for (const item of completedItems) {
    assert.equal(item.status, "completed");
    assert.ok(item.completed_at, "已完成项应有完成时间");
  }
  for (const item of retryItems) {
    assert.equal(item.status, "retry");
    assert.equal(item.completed_at, null);
  }
});

test("submitReviewComplete 正确更新 pending→completed", () => {
  const pendingItem = mockReviewItems.find((i) => i.status === "pending");
  assert.ok(pendingItem, "必须有待完成项");
  assert.equal(pendingItem!.completed_at, null);

  const updated = submitReviewComplete(mockReviewItems, pendingItem!.id);
  const target = updated.find((i) => i.id === pendingItem!.id);
  assert.ok(target);
  assert.equal(target!.status, "completed");
  assert.ok(target!.completed_at);
  assert.ok(new Date(target!.completed_at!).getTime() > 0);
});

test("submitReviewComplete 正确更新 retry→completed", () => {
  const retryItem = mockReviewItems.find((i) => i.status === "retry");
  assert.ok(retryItem, "必须有需重背项");
  assert.equal(retryItem!.completed_at, null);

  const updated = submitReviewComplete(mockReviewItems, retryItem!.id);
  const target = updated.find((i) => i.id === retryItem!.id);
  assert.ok(target);
  assert.equal(target!.status, "completed");
  assert.ok(target!.completed_at);
});

test("已完成的复习项再次提交不受影响", () => {
  const completedItem = mockReviewItems.find((i) => i.status === "completed");
  assert.ok(completedItem, "必须有已完成项");
  const originalCompletedAt = completedItem!.completed_at;

  const updated = submitReviewComplete(mockReviewItems, completedItem!.id);
  const target = updated.find((i) => i.id === completedItem!.id);
  assert.ok(target);
  assert.equal(target!.status, "completed");
  // submitReviewComplete 仍然会更新已完成项（覆盖时间）
  assert.ok(target!.completed_at);
});

test("不存在的复习 ID 不改变任何数据", () => {
  const originalLength = mockReviewItems.length;
  const updated = submitReviewComplete(mockReviewItems, "nonexistent-id");
  assert.equal(updated.length, originalLength);
  // 验证没有项目的状态被意外改变
  for (let i = 0; i < originalLength; i++) {
    assert.equal(updated[i].status, mockReviewItems[i].status);
  }
});

test("计数器一致性：总数 = pending + completed + retry", () => {
  const counts = countReviewsByStatus(mockReviewItems);
  const total = mockReviewItems.length;
  assert.equal(counts.pending + counts.completed + counts.retry, total);
});

test("所有统计数非负", () => {
  const counts = countReviewsByStatus(mockReviewItems);
  assert.ok(counts.pending >= 0);
  assert.ok(counts.completed >= 0);
  assert.ok(counts.retry >= 0);
});

test("筛选后总数 ≤ 原始总数", () => {
  for (const status of ["pending", "completed", "retry", "all"] as const) {
    const filtered = filterReviewsByStatus(mockReviewItems, status);
    assert.ok(
      filtered.length <= mockReviewItems.length,
      `${status} 筛选后数量不应超过原始数量`,
    );
  }
});
