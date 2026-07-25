import test from "node:test";
import assert from "node:assert/strict";

import { mockGetTeacherDashboard } from "../lib/teaching-mock";
import {
  MOCK_CLASS,
  MOCK_CLASS_B,
  MOCK_CLASSES,
} from "../lib/teaching-mock";

// ── mockGetTeacherDashboard ──

test("mockGetTeacherDashboard 返回教师姓名", async () => {
  const dashboard = await mockGetTeacherDashboard();
  assert.equal(dashboard.teacherName, "王老师");
});

test("mockGetTeacherDashboard 返回两个班级", async () => {
  const dashboard = await mockGetTeacherDashboard();
  assert.equal(dashboard.classes.length, 2);
});

test("mockGetTeacherDashboard 第一班有 activeLesson", async () => {
  const dashboard = await mockGetTeacherDashboard();
  const clsA = dashboard.classes.find((c) => c.classId === MOCK_CLASS.id);
  assert.ok(clsA, "初二英语A班应存在");
  assert.ok(clsA.activeLesson, "初二英语A班应有进行中课堂");
  assert.equal(clsA.activeLesson!.articleTitle, "Lesson 1: A Private Conversation");
  assert.equal(clsA.studentCount, 6);
});

test("mockGetTeacherDashboard 第二班有 lastCompletedLesson", async () => {
  const dashboard = await mockGetTeacherDashboard();
  const clsB = dashboard.classes.find((c) => c.classId === MOCK_CLASS_B.id);
  assert.ok(clsB, "初一英语B班应存在");
  assert.ok(clsB.lastCompletedLesson, "初一英语B班应有已完成课堂");
  assert.equal(clsB.lastCompletedLesson!.articleTitle, "Lesson 5: No Wrong Numbers");
  assert.equal(clsB.studentCount, 7);
});

test("mockGetTeacherDashboard 第二班无 activeLesson", async () => {
  const dashboard = await mockGetTeacherDashboard();
  const clsB = dashboard.classes.find((c) => c.classId === MOCK_CLASS_B.id);
  assert.ok(clsB);
  assert.equal(clsB.activeLesson, null);
});

test("mockGetTeacherDashboard 第一班无 lastCompletedLesson", async () => {
  const dashboard = await mockGetTeacherDashboard();
  const clsA = dashboard.classes.find((c) => c.classId === MOCK_CLASS.id);
  assert.ok(clsA);
  assert.equal(clsA.lastCompletedLesson, null);
});

test("mockGetTeacherDashboard 每班都有 recentArticles", async () => {
  const dashboard = await mockGetTeacherDashboard();
  for (const cls of dashboard.classes) {
    assert.ok(cls.recentArticles.length >= 1, `${cls.className} 应有近期文章`);
    for (const article of cls.recentArticles) {
      assert.ok(article.id);
      assert.ok(article.title);
      assert.ok(article.lessonDate);
      assert.ok(["draft", "confirmed"].includes(article.status));
    }
  }
});

test("mockGetTeacherDashboard 第一班包含草稿文章", async () => {
  const dashboard = await mockGetTeacherDashboard();
  const clsA = dashboard.classes.find((c) => c.classId === MOCK_CLASS.id);
  assert.ok(clsA);
  const draft = clsA.recentArticles.find((a) => a.status === "draft");
  assert.ok(draft, "第一班应有一篇草稿文章");
  assert.equal(draft.title, "Lesson 3: Please Send Me a Card");
});

// ── MOCK_CLASSES ──

test("MOCK_CLASSES 包含两个班级", () => {
  assert.equal(MOCK_CLASSES.length, 2);
});

test("MOCK_CLASS_B 有 7 名学生", () => {
  assert.equal(MOCK_CLASS_B.student_user_ids.length, 7);
});

test("MOCK_CLASS_B max_students 为 8", () => {
  assert.equal(MOCK_CLASS_B.max_students, 8);
});

test("两班同属一个机构", () => {
  assert.equal(MOCK_CLASS.institution_id, MOCK_CLASS_B.institution_id);
});

test("两班同属一个老师", () => {
  assert.equal(MOCK_CLASS.teacher_user_id, MOCK_CLASS_B.teacher_user_id);
});

// ── 边界情况 ──

test("mockGetTeacherDashboard 所有字段都有值", async () => {
  const dashboard = await mockGetTeacherDashboard();
  for (const cls of dashboard.classes) {
    assert.ok(cls.classId);
    assert.ok(cls.className);
    assert.ok(cls.gradeLabel);
    assert.ok(typeof cls.studentCount === "number");
    assert.ok(cls.recentArticles);
    // activeLesson 和 lastCompletedLesson 可为 null
  }
});
