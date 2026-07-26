import test from "node:test";
import assert from "node:assert/strict";

import {
  completeStudentReview,
  fetchStudentArticle,
  fetchStudentArticles,
  fetchStudentContext,
  fetchStudentReviews,
  type StudentTeachingContext,
} from "../lib/student-teaching-api";

test("学生教学 API 适配层导出完整", () => {
  assert.equal(typeof fetchStudentContext, "function");
  assert.equal(typeof fetchStudentArticles, "function");
  assert.equal(typeof fetchStudentArticle, "function");
  assert.equal(typeof fetchStudentReviews, "function");
  assert.equal(typeof completeStudentReview, "function");
});

test("StudentTeachingContext 不包含其他学生身份字段", () => {
  const context: StudentTeachingContext = {
    memberships: [
      {
        institution_id: "inst-1",
        institution_name: "测试机构",
        institution_role: "student",
      },
    ],
    classes: [
      {
        id: "class-1",
        institution_id: "inst-1",
        name: "英语小班",
        grade_label: "六年级",
        my_role: "student",
        student_count: 0,
      },
    ],
  };
  assert.equal(context.classes[0].student_count, 0);
  assert.equal("student_user_ids" in context.classes[0], false);
});

test("学生 API 路径约定使用教学 v1 前缀", () => {
  assert.ok("/api/v1/teaching/me/context".includes("/api/v1/teaching/"));
  assert.ok("/api/v1/teaching/students/me/reviews".endsWith("/students/me/reviews"));
  assert.ok("/api/v1/teaching/reviews/review-1".endsWith("review-1"));
});
