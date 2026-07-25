// Delta K12 教学 API Mock 数据
// 基于 API 契约 §6 Mock 响应样例，供前端独立开发使用

import type {
  Article,
  ArticleSegment,
  Class,
  InstitutionMember,
  Lesson,
  LessonBrief,
  LessonStatusResponse,
  RecitationEvidence,
  RecitationEvidenceDetail,
  RecitationSuggestion,
  SuggestionResponse,
  PaginatedResponse,
  StudentLessonStatus,
} from "./teaching-types";

// ── 固定 UUID ──

const INST_ID = "uuid-001";
const CLASS_ID = "c001-0001-0001-0000";
const ARTICLE_ID = "a001-0001-0001-0000";
const LESSON_ID = "l001-0001-0001-0000";

// ── 学生名单（6 人小班）──

export const MOCK_STUDENTS = [
  { user_id: "s001", name: "张三" },
  { user_id: "s002", name: "李四" },
  { user_id: "s003", name: "王五" },
  { user_id: "s004", name: "赵六" },
  { user_id: "s005", name: "钱七" },
  { user_id: "s006", name: "孙八" },
];

// ── 文章片段（8 段）──

export const MOCK_SEGMENTS: ArticleSegment[] = [
  {
    id: "seg001-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "paragraph",
    content: "Last week I went to the theatre.",
    context_before: null,
    context_after: "I had a very good seat.",
    sort_order: 1,
    ai_generated: false,
    teacher_confirmed: true,
  },
  {
    id: "seg002-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "key_sentence",
    content: "I had a very good seat.",
    context_before: "Last week I went to the theatre.",
    context_after: "The play was very interesting.",
    sort_order: 2,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg003-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "key_sentence",
    content: "I did not enjoy the play.",
    context_before: "The play was very interesting.",
    context_after: "A young man and a young woman were sitting behind me.",
    sort_order: 3,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg004-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "paragraph",
    content: "A young man and a young woman were sitting behind me. They were talking loudly.",
    context_before: "I did not enjoy the play.",
    context_after: "I looked at the man and the woman angrily.",
    sort_order: 4,
    ai_generated: false,
    teacher_confirmed: true,
  },
  {
    id: "seg005-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "key_sentence",
    content: "I looked at the man and the woman angrily.",
    context_before: "They were talking loudly.",
    context_after: "In the end, I could not bear it.",
    sort_order: 5,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg006-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "vocabulary",
    content: "theatre",
    context_before: null,
    context_after: null,
    sort_order: 6,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg007-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "vocabulary",
    content: "bear (忍受)",
    context_before: null,
    context_after: null,
    sort_order: 7,
    ai_generated: true,
    teacher_confirmed: true,
  },
  {
    id: "seg008-0001-0001-0001",
    article_id: ARTICLE_ID,
    segment_type: "key_sentence",
    content: "It's none of your business.",
    context_before: "I turned round again and said angrily.",
    context_after: null,
    sort_order: 8,
    ai_generated: true,
    teacher_confirmed: true,
  },
];

// ── 班级 ──

const CLASS2_ID = "c002-0001-0001-0000";

export const MOCK_CLASS: Class = {
  id: CLASS_ID,
  institution_id: INST_ID,
  name: "初二英语A班",
  grade_label: "八年级",
  teacher_user_id: "t001",
  student_user_ids: MOCK_STUDENTS.map((s) => s.user_id),
  max_students: 8,
  created_at: "2026-07-10T00:00:00Z",
  updated_at: "2026-07-20T10:00:00Z",
};

export const MOCK_CLASS_B: Class = {
  id: CLASS2_ID,
  institution_id: INST_ID,
  name: "初一英语B班",
  grade_label: "七年级",
  teacher_user_id: "t001",
  student_user_ids: ["s101", "s102", "s103", "s104", "s105", "s106", "s107"],
  max_students: 8,
  created_at: "2026-07-12T00:00:00Z",
  updated_at: "2026-07-25T08:00:00Z",
};

/** 老师所有班级 */
export const MOCK_CLASSES: Class[] = [MOCK_CLASS, MOCK_CLASS_B];

// ── 文章 ──

export const MOCK_ARTICLE: Article = {
  id: ARTICLE_ID,
  institution_id: INST_ID,
  class_id: CLASS_ID,
  title: "Lesson 1: A Private Conversation",
  body: "Last week I went to the theatre. I had a very good seat. The play was very interesting. I did not enjoy the play. A young man and a young woman were sitting behind me. They were talking loudly. I looked at the man and the woman angrily. In the end, I could not bear it. I turned round again and said angrily, 'It's none of your business.'",
  source_note: "新概念英语第二册第1课，已获授权",
  lesson_date: "2026-07-26",
  teacher_user_id: "t001",
  status: "confirmed",
  segments: MOCK_SEGMENTS,
  created_at: "2026-07-25T10:00:00Z",
  updated_at: "2026-07-25T12:00:00Z",
};

const ARTICLE2_ID = "a002-0001-0001-0000";

export const MOCK_ARTICLE_B: Article = {
  id: ARTICLE2_ID,
  institution_id: INST_ID,
  class_id: CLASS2_ID,
  title: "Lesson 5: No Wrong Numbers",
  body: "Mr. James Scott has a garage in Silbury and now he has just bought another garage in Pinhurst. Pinhurst is only five miles from Silbury, but Mr. Scott cannot get a telephone for his new garage, so he has just bought twelve pigeons.",
  source_note: "新概念英语第二册第5课，已获授权",
  lesson_date: "2026-07-24",
  teacher_user_id: "t001",
  status: "confirmed",
  created_at: "2026-07-23T10:00:00Z",
  updated_at: "2026-07-23T14:00:00Z",
};

export const MOCK_ARTICLE_C: Article = {
  id: "a003-0001-0001-0000",
  institution_id: INST_ID,
  class_id: CLASS_ID,
  title: "Lesson 3: Please Send Me a Card",
  body: "Postcards always spoil my holidays. Last summer, I went to Italy. I visited museums and sat in public gardens. A friendly waiter taught me a few words of Italian.",
  source_note: "新概念英语第二册第3课，已获授权",
  lesson_date: "2026-07-28",
  teacher_user_id: "t001",
  status: "draft",
  created_at: "2026-07-25T16:00:00Z",
  updated_at: "2026-07-25T16:00:00Z",
};

// ── 课堂 ──

export const MOCK_LESSON: Lesson = {
  id: LESSON_ID,
  institution_id: INST_ID,
  class_id: CLASS_ID,
  article_id: ARTICLE_ID,
  teacher_user_id: "t001",
  lesson_date: "2026-07-26",
  status: "in_progress",
  started_at: "2026-07-26T08:00:00Z",
  ended_at: null,
  created_at: "2026-07-26T08:00:00Z",
  updated_at: "2026-07-26T08:00:00Z",
};

const LESSON2_ID = "l002-0001-0001-0000";

export const MOCK_LESSON_B: Lesson = {
  id: LESSON2_ID,
  institution_id: INST_ID,
  class_id: CLASS2_ID,
  article_id: ARTICLE2_ID,
  teacher_user_id: "t001",
  lesson_date: "2026-07-24",
  status: "completed",
  started_at: "2026-07-24T08:00:00Z",
  ended_at: "2026-07-24T09:30:00Z",
  created_at: "2026-07-24T08:00:00Z",
  updated_at: "2026-07-24T09:30:00Z",
};

// ── 学生课堂状态 ──

export const MOCK_LESSON_STATUS: LessonStatusResponse = {
  lesson_id: LESSON_ID,
  lesson_status: "in_progress",
  total_segments: 8,
  student_statuses: [
    {
      student_user_id: "s001",
      student_name: "张三",
      checked_count: 6,
      total_segments: 8,
      last_result: "fluent",
      needs_retry: false,
    },
    {
      student_user_id: "s002",
      student_name: "李四",
      checked_count: 2,
      total_segments: 8,
      last_result: "hesitant",
      needs_retry: false,
    },
    {
      student_user_id: "s003",
      student_name: "王五",
      checked_count: 5,
      total_segments: 8,
      last_result: "retry_required",
      needs_retry: true,
    },
    {
      student_user_id: "s004",
      student_name: "赵六",
      checked_count: 0,
      total_segments: 8,
      last_result: null,
      needs_retry: false,
    },
    {
      student_user_id: "s005",
      student_name: "钱七",
      checked_count: 8,
      total_segments: 8,
      last_result: "fluent",
      needs_retry: false,
    },
    {
      student_user_id: "s006",
      student_name: "孙八",
      checked_count: 3,
      total_segments: 8,
      last_result: "omitted",
      needs_retry: false,
    },
  ],
};

// ── 抽背证据（已记录）──

let mockEvidences: RecitationEvidenceDetail[] = [
  {
    id: "ev001-0001-0001-0000",
    institution_id: INST_ID,
    lesson_id: LESSON_ID,
    student_user_id: "s001",
    segment_id: "seg002-0001-0001-0001",
    student_name: "张三",
    segment_content: "I had a very good seat.",
    segment_type: "key_sentence",
    result: "fluent",
    teacher_note: null,
    recorded_at: "2026-07-26T08:05:00Z",
  },
  {
    id: "ev002-0001-0001-0000",
    institution_id: INST_ID,
    lesson_id: LESSON_ID,
    student_user_id: "s002",
    segment_id: "seg002-0001-0001-0001",
    student_name: "李四",
    segment_content: "I had a very good seat.",
    segment_type: "key_sentence",
    result: "hesitant",
    teacher_note: "提示了开头两个词后完成",
    recorded_at: "2026-07-26T08:10:00Z",
  },
  {
    id: "ev003-0001-0001-0000",
    institution_id: INST_ID,
    lesson_id: LESSON_ID,
    student_user_id: "s003",
    segment_id: "seg005-0001-0001-0001",
    student_name: "王五",
    segment_content: "I looked at the man and the woman angrily.",
    segment_type: "key_sentence",
    result: "retry_required",
    teacher_note: "整句无法完成",
    recorded_at: "2026-07-26T08:15:00Z",
  },
];

// ── 课后简报 ──

export const MOCK_LESSON_BRIEF: LessonBrief = {
  lesson_id: LESSON_ID,
  class_id: CLASS_ID,
  article_title: "Lesson 1: A Private Conversation",
  lesson_date: "2026-07-26",
  checked_student_count: 6,
  unchecked_student_ids: [],
  total_evidences: 42,
  result_distribution: {
    fluent: 18,
    hesitant: 14,
    omitted: 7,
    retry_required: 3,
  },
  top_problem_segments: [
    {
      segment_id: "seg008-0001-0001-0001",
      content: "It's none of your business.",
      retry_count: 3,
    },
    {
      segment_id: "seg005-0001-0001-0001",
      content: "I looked at the man and the woman angrily.",
      retry_count: 2,
    },
  ],
  student_summaries: [
    {
      student_user_id: "s001",
      student_name: "张三",
      evidences_recorded: 8,
      pending_review_count: 1,
      retry_review_count: 0,
    },
    {
      student_user_id: "s002",
      student_name: "李四",
      evidences_recorded: 7,
      pending_review_count: 3,
      retry_review_count: 1,
    },
    {
      student_user_id: "s003",
      student_name: "王五",
      evidences_recorded: 6,
      pending_review_count: 4,
      retry_review_count: 2,
    },
    {
      student_user_id: "s004",
      student_name: "赵六",
      evidences_recorded: 5,
      pending_review_count: 2,
      retry_review_count: 0,
    },
    {
      student_user_id: "s005",
      student_name: "钱七",
      evidences_recorded: 8,
      pending_review_count: 0,
      retry_review_count: 0,
    },
    {
      student_user_id: "s006",
      student_name: "孙八",
      evidences_recorded: 8,
      pending_review_count: 2,
      retry_review_count: 1,
    },
  ],
  parent_draft:
    "尊敬的家长：您好！本周英语课我们学习了《A Private Conversation》一文。全班6名同学完成了课堂背诵检查，其中3位同学表现优秀。部分同学在长难句的背诵上还需要加强练习，建议在家中每天用10分钟进行分段朗读和复述。",
  generated_at: "2026-07-26T09:30:00Z",
};

// ── 机构成员 ──

export const MOCK_MEMBERS: InstitutionMember[] = [
  {
    id: "mem-001-0001-0000",
    institution_id: INST_ID,
    user_id: "t001",
    user_name: "王老师",
    institution_role: "teacher",
    created_at: "2026-07-01T00:00:00Z",
  },
  ...MOCK_STUDENTS.map((s, i) => ({
    id: `mem-s${i + 1}-0001-0000`,
    institution_id: INST_ID,
    user_id: s.user_id,
    user_name: s.name,
    institution_role: "student" as const,
    created_at: "2026-07-10T00:00:00Z",
  })),
];

// ── Mock API 函数 ──

let evidenceCounter = 3;
let mockStatus = { ...MOCK_LESSON_STATUS };
let mockLessonState = { ...MOCK_LESSON };

function delay(ms = 200): Promise<void> {
  return new Promise((r) => setTimeout(r, ms));
}

/** 获取课堂状态 */
export async function mockGetLessonStatus(): Promise<LessonStatusResponse> {
  await delay();
  return { ...mockStatus, student_statuses: mockStatus.student_statuses.map((s) => ({ ...s })) };
}

/** 获取文章及片段 */
export async function mockGetArticle(): Promise<Article> {
  await delay();
  return { ...MOCK_ARTICLE, segments: MOCK_SEGMENTS.map((s) => ({ ...s })) };
}

/** 获取抽背证据列表 */
export async function mockGetEvidences(params?: {
  student_user_id?: string;
}): Promise<PaginatedResponse<RecitationEvidenceDetail>> {
  await delay();
  let items = mockEvidences.map((e) => ({ ...e }));
  if (params?.student_user_id) {
    items = items.filter((e) => e.student_user_id === params.student_user_id);
  }
  return { items, total: items.length, page: 1, page_size: 50 };
}

/** 记录抽背结果 */
export async function mockCreateEvidence(
  req: {
    student_user_id: string;
    segment_id: string;
    result: "fluent" | "hesitant" | "omitted" | "retry_required";
    teacher_note?: string | null;
  },
): Promise<RecitationEvidence> {
  await delay();
  evidenceCounter++;
  const student = MOCK_STUDENTS.find((s) => s.user_id === req.student_user_id);
  const segment = MOCK_SEGMENTS.find((s) => s.id === req.segment_id);

  const evidence: RecitationEvidenceDetail = {
    id: `ev${String(evidenceCounter).padStart(3, "0")}-0001-0001-0000`,
    institution_id: INST_ID,
    lesson_id: LESSON_ID,
    student_user_id: req.student_user_id,
    segment_id: req.segment_id,
    result: req.result,
    teacher_note: req.teacher_note ?? null,
    student_name: student?.name,
    segment_content: segment?.content,
    segment_type: segment?.segment_type,
    recorded_at: new Date().toISOString(),
  };

  // 幂等覆盖
  const existingIdx = mockEvidences.findIndex(
    (e) =>
      e.student_user_id === req.student_user_id &&
      e.segment_id === req.segment_id,
  );
  if (existingIdx >= 0) {
    mockEvidences[existingIdx] = evidence;
  } else {
    mockEvidences.push(evidence);
  }

  // 更新课堂状态
  updateStudentStatus(req.student_user_id, req.result);

  return evidence;
}

function updateStudentStatus(
  studentUserId: string,
  result: "fluent" | "hesitant" | "omitted" | "retry_required",
) {
  const status = mockStatus.student_statuses.find(
    (s) => s.student_user_id === studentUserId,
  );
  if (!status) return;
  status.last_result = result;
  status.needs_retry = result === "retry_required";
  // 计算该学生已有多少不重复的 segment 检查
  const studentSegmentIds = new Set(
    mockEvidences
      .filter((e) => e.student_user_id === studentUserId)
      .map((e) => e.segment_id),
  );
  status.checked_count = studentSegmentIds.size;
}

/** 获取抽背建议 */
export async function mockGetSuggestions(
  strategy: "unchecked_first" | "retry_first" | "random",
): Promise<SuggestionResponse> {
  await delay();

  const suggestions: RecitationSuggestion[] = [];

  if (strategy === "unchecked_first") {
    for (const student of MOCK_STUDENTS) {
      const checkedIds = new Set(
        mockEvidences
          .filter((e) => e.student_user_id === student.user_id)
          .map((e) => e.segment_id),
      );
      for (const seg of MOCK_SEGMENTS) {
        if (!checkedIds.has(seg.id)) {
          suggestions.push({
            student_user_id: student.user_id,
            student_name: student.name,
            segment_id: seg.id,
            segment_content: seg.content,
            segment_type: seg.segment_type,
            reason: `该学生尚未被检查此片段`,
          });
          break; // 每人只取第一个未检查
        }
      }
    }
  } else if (strategy === "retry_first") {
    const retryStudents = mockStatus.student_statuses.filter((s) => s.needs_retry);
    for (const student of retryStudents) {
      const retrySegs = mockEvidences.filter(
        (e) => e.student_user_id === student.student_user_id && e.result === "retry_required",
      );
      for (const ev of retrySegs) {
        const seg = MOCK_SEGMENTS.find((s) => s.id === ev.segment_id);
        if (seg) {
          suggestions.push({
            student_user_id: student.student_user_id,
            student_name: student.student_name,
            segment_id: seg.id,
            segment_content: seg.content,
            segment_type: seg.segment_type,
            reason: "该学生需要重新背诵此片段",
          });
        }
      }
    }
  } else {
    // random: 随机选学生 + 随机选片段
    const shuffledStudents = [...MOCK_STUDENTS].sort(() => Math.random() - 0.5);
    const shuffledSegs = [...MOCK_SEGMENTS].sort(() => Math.random() - 0.5);
    for (let i = 0; i < Math.min(3, shuffledStudents.length); i++) {
      const student = shuffledStudents[i];
      const seg = shuffledSegs[i];
      suggestions.push({
        student_user_id: student.user_id,
        student_name: student.name,
        segment_id: seg.id,
        segment_content: seg.content,
        segment_type: seg.segment_type,
        reason: "随机抽取",
      });
    }
  }

  // 计算剩余未检查总数
  let totalRemaining = 0;
  for (const student of MOCK_STUDENTS) {
    const checkedIds = new Set(
      mockEvidences
        .filter((e) => e.student_user_id === student.user_id)
        .map((e) => e.segment_id),
    );
    totalRemaining += MOCK_SEGMENTS.length - checkedIds.size;
  }

  return { suggestions, strategy, total_remaining: totalRemaining };
}

/** 结束课堂 */
export async function mockEndLesson(): Promise<Lesson> {
  await delay();
  mockLessonState = {
    ...mockLessonState,
    status: "completed",
    ended_at: new Date().toISOString(),
  };
  mockStatus = {
    ...mockStatus,
    lesson_status: "completed",
  };
  return { ...mockLessonState };
}

/** 获取课后简报 */
export async function mockGetLessonBrief(): Promise<LessonBrief> {
  await delay();
  return { ...MOCK_LESSON_BRIEF };
}

/** 获取课堂信息 */
export async function mockGetLesson(): Promise<Lesson> {
  await delay();
  return { ...mockLessonState };
}

/** 获取班级信息 */
export async function mockGetClass(): Promise<Class> {
  await delay();
  return { ...MOCK_CLASS };
}

// ── 教师入口页 ──

import type { TeacherDashboard } from "./teaching-types";

const ALL_ARTICLES = [MOCK_ARTICLE, MOCK_ARTICLE_B, MOCK_ARTICLE_C];
const ALL_LESSONS = [MOCK_LESSON, MOCK_LESSON_B];

/** 获取教师入口仪表盘数据 */
export async function mockGetTeacherDashboard(): Promise<TeacherDashboard> {
  await delay(300);

  return {
    teacherName: "王老师",
    classes: [
      {
        classId: CLASS_ID,
        className: "初二英语A班",
        gradeLabel: "八年级",
        studentCount: MOCK_STUDENTS.length,
        recentArticles: [
          {
            id: ARTICLE_ID,
            title: "Lesson 1: A Private Conversation",
            lessonDate: "2026-07-26",
            status: "confirmed",
          },
          {
            id: "a003-0001-0001-0000",
            title: "Lesson 3: Please Send Me a Card",
            lessonDate: "2026-07-28",
            status: "draft",
          },
        ],
        activeLesson: {
          lessonId: LESSON_ID,
          articleTitle: "Lesson 1: A Private Conversation",
          lessonDate: "2026-07-26",
        },
        lastCompletedLesson: null,
      },
      {
        classId: CLASS2_ID,
        className: "初一英语B班",
        gradeLabel: "七年级",
        studentCount: 7,
        recentArticles: [
          {
            id: ARTICLE2_ID,
            title: "Lesson 5: No Wrong Numbers",
            lessonDate: "2026-07-24",
            status: "confirmed",
          },
        ],
        activeLesson: null,
        lastCompletedLesson: {
          lessonId: LESSON2_ID,
          articleTitle: "Lesson 5: No Wrong Numbers",
          lessonDate: "2026-07-24",
        },
      },
    ],
  };
}
