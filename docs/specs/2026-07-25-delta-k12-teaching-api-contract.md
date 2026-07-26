# Delta K12 初中英语小班：教学 API 契约

> 本文件是前端与后端共享的接口契约。所有字段名、枚举值、URL 路径和权限规则以本文为准。
> 展示层中文化由前端独立完成，API 层不返回中文标签。

## 1. 通用约定

### 1.1 Base URL

```
/api/v1/teaching
```

与项目现有学习 API（`/api/v1/...`）保持一致的版本前缀。

### 1.2 认证与角色模型

所有请求必须携带当前登录用户的 session token（与现有认证体系一致）。本契约不修改认证行为。

**全局角色（现有认证体系，不可变）：**

本契约不新增全局角色、不修改 auth 的 `admin` / `user` 枚举。下表中的 `platform_admin` 是产品术语，实际对应现有认证角色 `role == "admin"`。

| 全局角色（auth 枚举） | 产品术语 | 含义 |
| --- | --- | --- |
| `admin` | platform_admin | 平台管理员，可创建机构、管理全局配置 |
| `user` | — | 普通用户，具体权限由机构成员关系决定 |

**机构角色（本契约新增，由 InstitutionMembership 定义）：**

| 机构角色 | 含义 |
| --- | --- |
| `institution_admin` | 机构管理员，管理本机构成员、班级与教师 |
| `teacher` | 教师，管理自己班级的文章、课堂与抽背 |
| `student` | 学生，查看自己的文章与复习任务 |

一个 `user` 可在不同机构拥有不同角色。教师/学生身份**仅**由机构成员关系决定，不改变全局 `admin` / `user` 角色。

### 1.3 分页

列表接口统一分页 query 参数：

| 参数 | 类型 | 默认值 |
| --- | --- | --- |
| `page` | int | 1 |
| `page_size` | int | 20 |

列表响应统一包裹：

```json
{
  "items": [],
  "total": 80,
  "page": 1,
  "page_size": 20
}
```

### 1.4 ID 格式

所有实体 ID 使用 UUID v4，如 `"a3f2b1c4-5d6e-7f8a-9b0c-1d2e3f4a5b6c"`。

### 1.5 时间格式

所有时间使用 ISO 8601 UTC，如 `"2026-07-25T08:30:00Z"`。纯日期使用 `"2026-07-25"`。

### 1.6 抽背结果枚举（API 层）

| 枚举值 | 含义 | 前端中文化 |
| --- | --- | --- |
| `fluent` | 流利背诵，无提示 | 熟练 |
| `hesitant` | 有停顿或提示后完成 | 有停顿 |
| `omitted` | 漏词、漏句 | 漏词漏句 |
| `retry_required` | 无法完成，需重新背诵 | 需重背 |

API 只传输枚举值。前端在展示层做 `fluent → "熟练"` 等映射。

### 1.7 文章片段类型枚举

| 枚举值 | 含义 |
| --- | --- |
| `paragraph` | 段落原文 |
| `key_sentence` | 关键句 |
| `vocabulary` | 词汇/短语 |
| `grammar_note` | 语法提示 |

### 1.8 课堂状态枚举

| 枚举值 | 含义 |
| --- | --- |
| `in_progress` | 课堂进行中 |
| `completed` | 已下课 |

### 1.9 复习项目状态枚举

| 枚举值 | 含义 |
| --- | --- |
| `pending` | 待完成 |
| `completed` | 已完成 |
| `retry` | 需重背（由 retry_required 抽背结果强制产生） |

### 1.10 复习类型枚举

| 枚举值 | 含义 |
| --- | --- |
| `cloze` | 挖空填空 |
| `recall` | 无提示回忆/复述 |
| `reorder` | 句子排序 |
| `mixed` | 混合复习 |

### 1.11 抽背建议类型枚举

| 枚举值 | 含义 |
| --- | --- |
| `unchecked_first` | 未检查优先 |
| `retry_first` | 需重背优先 |
| `random` | 随机抽取 |

### 1.12 机构角色枚举

| 枚举值 | 含义 |
| --- | --- |
| `institution_admin` | 机构管理员 |
| `teacher` | 教师 |
| `student` | 学生 |

---

## 2. 数据模型 JSON 字段

### 2.1 机构（Institution）

机构不再内嵌 `admin_user_ids`。机构成员与角色统一由 `InstitutionMembership`（§2.2）管理。

```json
{
  "id": "uuid",
  "name": "阳光英语培训中心",
  "created_at": "2026-07-01T00:00:00Z",
  "updated_at": "2026-07-20T10:00:00Z"
}
```

### 2.2 机构成员关系（InstitutionMembership）

将全局用户绑定到机构的角色。一个用户可在多个机构拥有不同角色。

```json
{
  "id": "uuid",
  "institution_id": "uuid",
  "user_id": "uuid",
  "institution_role": "teacher",
  "created_at": "2026-07-01T00:00:00Z"
}
```

**规则：**
- 班级的 `teacher_user_id` 必须对应一条 `institution_role = "teacher"` 的成员关系。
- 班级的 `student_user_ids` 中每个 user 必须对应一条 `institution_role = "student"` 的成员关系。
- 成员关系创建时校验 `user_id` 不得跨机构重复（同一 user 在同一机构只能有一条成员关系）。
- `institution_role` 只能为 `institution_admin | teacher | student`。

### 2.3 班级（Class）

```json
{
  "id": "uuid",
  "institution_id": "uuid",
  "name": "初二英语A班",
  "grade_label": "八年级",
  "teacher_user_id": "uuid",
  "student_user_ids": ["uuid", "uuid", "uuid", "uuid", "uuid", "uuid"],
  "max_students": 8,
  "created_at": "2026-07-10T00:00:00Z",
  "updated_at": "2026-07-20T10:00:00Z"
}
```

**注意：** `student_user_ids` 仅在 `institution_admin` 和 `teacher` 角色的响应中返回。学生通过 `GET /classes/{class_id}/me` 获取自己的班级最小信息，不暴露其他学生数据（详见 §3.2.1）。

### 2.4 文章单元（Article）

```json
{
  "id": "uuid",
  "institution_id": "uuid",
  "class_id": "uuid",
  "title": "Lesson 1: A Private Conversation",
  "body": "Last week I went to the theatre...",
  "source_note": "新概念英语第二册第1课，已获授权",
  "lesson_date": "2026-07-26",
  "teacher_user_id": "uuid",
  "status": "draft",
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T12:00:00Z"
}
```

`status` 枚举：`draft | confirmed`。只有 `confirmed` 的文章才能启动课堂。

### 2.5 文章片段（ArticleSegment）

```json
{
  "id": "uuid",
  "article_id": "uuid",
  "segment_type": "key_sentence",
  "content": "I had a very good seat.",
  "context_before": "The play was very interesting.",
  "context_after": "The play was very interesting. I did not enjoy it.",
  "sort_order": 2,
  "ai_generated": true,
  "teacher_confirmed": true,
  "created_at": "2026-07-25T10:05:00Z",
  "updated_at": "2026-07-25T12:10:00Z"
}
```

### 2.6 课堂（Lesson）

```json
{
  "id": "uuid",
  "institution_id": "uuid",
  "class_id": "uuid",
  "article_id": "uuid",
  "teacher_user_id": "uuid",
  "lesson_date": "2026-07-26",
  "status": "in_progress",
  "started_at": "2026-07-26T08:00:00Z",
  "ended_at": null,
  "created_at": "2026-07-26T08:00:00Z",
  "updated_at": "2026-07-26T08:00:00Z"
}
```

### 2.7 抽背证据（RecitationEvidence）

```json
{
  "id": "uuid",
  "institution_id": "uuid",
  "lesson_id": "uuid",
  "student_user_id": "uuid",
  "segment_id": "uuid",
  "result": "hesitant",
  "teacher_note": "提示了开头两个词后完成",
  "recorded_at": "2026-07-26T08:35:00Z"
}
```

### 2.8 复习项目（ReviewItem）

```json
{
  "id": "uuid",
  "institution_id": "uuid",
  "student_user_id": "uuid",
  "segment_id": "uuid",
  "evidence_id": "uuid",
  "review_type": "cloze",
  "status": "pending",
  "due_date": "2026-07-27",
  "completed_at": null,
  "created_at": "2026-07-26T09:00:00Z",
  "updated_at": "2026-07-26T09:00:00Z"
}
```

### 2.9 课堂学生检查状态（内嵌，非独立实体）

```json
{
  "student_user_id": "uuid",
  "student_name": "张三",
  "checked_count": 3,
  "total_segments": 8,
  "last_result": "hesitant",
  "needs_retry": true
}
```

用于 `GET /api/v1/teaching/lessons/{lesson_id}/status` 响应中汇总每位学生的当前检查进度。此端点仅 `teacher` 可访问，学生不可见其他学生的检查状态。

### 2.10 课后简报（LessonBrief，只读聚合）

```json
{
  "lesson_id": "uuid",
  "class_id": "uuid",
  "article_title": "Lesson 1: A Private Conversation",
  "lesson_date": "2026-07-26",
  "checked_student_count": 6,
  "unchecked_student_ids": ["uuid", "uuid"],
  "total_evidences": 42,
  "result_distribution": {
    "fluent": 18,
    "hesitant": 14,
    "omitted": 7,
    "retry_required": 3
  },
  "top_problem_segments": [
    {
      "segment_id": "uuid",
      "content": "I looked at the man and the woman angrily.",
      "retry_count": 3
    }
  ],
  "student_summaries": [
    {
      "student_user_id": "uuid",
      "student_name": "张三",
      "evidences_recorded": 6,
      "pending_review_count": 4,
      "retry_review_count": 1
    }
  ],
  "parent_draft": "尊敬的家长：...（AI生成草稿，待老师编辑）",
  "generated_at": "2026-07-26T09:30:00Z"
}
```

### 2.11 班级最小信息（ClassMinimal，学生视角）

```json
{
  "id": "uuid",
  "institution_id": "uuid",
  "name": "初二英语A班",
  "grade_label": "八年级",
  "teacher_name": "王老师",
  "my_role": "student",
  "created_at": "2026-07-10T00:00:00Z"
}
```

用于 `GET /api/v1/teaching/classes/{class_id}/me`（学生端点）。不包含 `student_user_ids`、`teacher_user_id` 或其他学生信息。

---

## 3. API 路径与请求/响应

### 3.0 机构 Bootstrap（平台管理员专属）

#### POST `/api/v1/teaching/institutions`

**角色**：`platform_admin`（即现有 auth 的 `role == "admin"`；非机构角色，不新增全局枚举值）

创建第一家机构并自动将创建者设为该机构的 `institution_admin`。这是 MVP 中创建机构的唯一入口。

```json
// 请求
{
  "name": "阳光英语培训中心"
}

// 响应 201
{
  "id": "uuid",
  "name": "阳光英语培训中心",
  "created_at": "2026-07-26T00:00:00Z",
  "updated_at": "2026-07-26T00:00:00Z"
}
```

---

### 3.1 机构与成员管理

#### GET `/api/v1/teaching/institutions/{institution_id}`

**角色**：`institution_admin | teacher | student`（限本机构成员）

获取机构信息。

```json
// 响应 200
{
  "id": "uuid",
  "name": "阳光英语培训中心",
  "created_at": "2026-07-01T00:00:00Z",
  "updated_at": "2026-07-20T10:00:00Z"
}
```

#### PUT `/api/v1/teaching/institutions/{institution_id}`

**角色**：`institution_admin`

更新机构名称。

```json
// 请求
{
  "name": "阳光英语培训中心（旗舰校）"
}

// 响应 200
{
  "id": "uuid",
  "name": "阳光英语培训中心（旗舰校）",
  "created_at": "2026-07-01T00:00:00Z",
  "updated_at": "2026-07-26T00:00:00Z"
}
```

#### POST `/api/v1/teaching/institutions/{institution_id}/members`

**角色**：`institution_admin`

向机构添加成员。

```json
// 请求
{
  "user_id": "uuid",
  "institution_role": "teacher"
}

// 响应 201
{
  "id": "uuid",
  "institution_id": "uuid",
  "user_id": "uuid",
  "institution_role": "teacher",
  "created_at": "2026-07-26T00:00:00Z"
}

// 错误 409 — 同一用户已在该机构有成员关系
{
  "error": "MEMBERSHIP_ALREADY_EXISTS",
  "message": "该用户已是本机构成员（角色: student）"
}

// 错误 403 — user_id 不属于当前机构所属租户范围
{
  "error": "USER_NOT_IN_SCOPE",
  "message": "该用户无法加入此机构"
}
```

#### DELETE `/api/v1/teaching/institutions/{institution_id}/members/{user_id}`

**角色**：`institution_admin`

移除机构成员。若该成员是某班级的唯一老师，拒绝删除（409）。

```json
// 响应 204 (no content)

// 错误 409
{
  "error": "MEMBER_IS_SOLE_TEACHER",
  "message": "该教师是班级「初二英语A班」的唯一任课老师，请先转移或解散班级"
}
```

#### GET `/api/v1/teaching/institutions/{institution_id}/members?page=1&page_size=50&institution_role=teacher`

**角色**：`institution_admin | teacher`

查询机构成员列表。`teacher` 角色只能查看同机构成员的基本信息（`user_id`、`name`、`institution_role`）。

```json
// 响应 200
{
  "items": [
    {
      "id": "uuid",
      "institution_id": "uuid",
      "user_id": "uuid",
      "user_name": "王老师",
      "institution_role": "teacher",
      "created_at": "2026-07-01T00:00:00Z"
    },
    {
      "id": "uuid",
      "institution_id": "uuid",
      "user_id": "uuid",
      "user_name": "张三",
      "institution_role": "student",
      "created_at": "2026-07-01T00:00:00Z"
    }
  ],
  "total": 2,
  "page": 1,
  "page_size": 50
}
```

---

### 3.2 班级

#### POST `/api/v1/teaching/institutions/{institution_id}/classes`

**角色**：`institution_admin | teacher`

创建班级。`teacher_user_id` 的确定规则：

- **`institution_admin`**：可在请求体中指定 `teacher_user_id`，该 user 必须是本机构 `institution_role = "teacher"` 的成员。跨机构 user_id 返回 403。
- **`teacher`**：`teacher_user_id` 由当前登录 session 确定，客户端不可传递。若请求体中包含 `teacher_user_id` 且与当前用户不一致，返回 403。

```json
// 请求（institution_admin）
{
  "name": "初二英语A班",
  "grade_label": "八年级",
  "teacher_user_id": "uuid"
}

// 请求（teacher — teacher_user_id 不可传）
{
  "name": "初二英语A班",
  "grade_label": "八年级"
}

// 响应 201
{
  "id": "uuid",
  "institution_id": "uuid",
  "name": "初二英语A班",
  "grade_label": "八年级",
  "teacher_user_id": "uuid",
  "student_user_ids": [],
  "max_students": 8,
  "created_at": "2026-07-26T00:00:00Z",
  "updated_at": "2026-07-26T00:00:00Z"
}

// 错误 403 — teacher 试图为其他老师创建班级
{
  "error": "TEACHER_MISMATCH",
  "message": "教师只能为自己创建班级"
}

// 错误 403 — teacher_user_id 不是本机构 teacher 角色成员
{
  "error": "NOT_INSTITUTION_TEACHER",
  "message": "指定用户不是本机构的教师成员"
}
```

#### GET `/api/v1/teaching/institutions/{institution_id}/classes?page=1&page_size=20`

**角色**：`institution_admin | teacher`

- `institution_admin`：返回机构下所有班级。
- `teacher`：只返回自己任教的班级。

```json
// 响应 200
{
  "items": [
    {
      "id": "uuid",
      "institution_id": "uuid",
      "name": "初二英语A班",
      "grade_label": "八年级",
      "teacher_user_id": "uuid",
      "student_user_ids": ["uuid", "uuid", "uuid"],
      "max_students": 8,
      "created_at": "2026-07-10T00:00:00Z",
      "updated_at": "2026-07-20T10:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

#### GET `/api/v1/teaching/classes/{class_id}`

**角色**：`institution_admin | teacher`（仅限本机构班级）

返回班级详情，含完整学生列表。

```json
// 响应 200
{
  "id": "uuid",
  "institution_id": "uuid",
  "name": "初二英语A班",
  "grade_label": "八年级",
  "teacher_user_id": "uuid",
  "student_user_ids": ["uuid", ...],
  "max_students": 8,
  "created_at": "2026-07-10T00:00:00Z",
  "updated_at": "2026-07-20T10:00:00Z"
}
```

**注意：** 学生不能调用此端点。学生获取自己班级信息使用 `GET /classes/{class_id}/me`（见 §3.2.1）。

#### GET `/api/v1/teaching/classes/{class_id}/me`

**角色**：`student`（仅限本人所在班级）

返回学生视角的班级最小信息，不包含其他学生的 ID、姓名、抽背状态或复习状态。

```json
// 响应 200
{
  "id": "uuid",
  "institution_id": "uuid",
  "name": "初二英语A班",
  "grade_label": "八年级",
  "teacher_name": "王老师",
  "my_role": "student",
  "created_at": "2026-07-10T00:00:00Z"
}
```

#### PUT `/api/v1/teaching/classes/{class_id}`

**角色**：`institution_admin | teacher`（teacher 仅限自己班级）

更新班级名称或年级标签。

```json
// 请求
{
  "name": "初二英语A班（暑期）",
  "grade_label": "八年级"
}

// 响应 200
{ /* 更新后的 class 对象 */ }
```

#### POST `/api/v1/teaching/classes/{class_id}/students`

**角色**：`institution_admin | teacher`（teacher 仅限自己班级）

添加学生。被添加的 user 必须已是本机构 `institution_role = "student"` 的成员。跨机构 user_id 返回 403。`student_user_ids` 长度 ≤ `max_students` 时允许。

```json
// 请求
{
  "user_id": "uuid"
}

// 响应 200
{ /* 更新后的 class 对象 */ }

// 错误 409
{
  "error": "CLASS_FULL",
  "message": "班级已达最大人数 8 人"
}

// 错误 403
{
  "error": "NOT_INSTITUTION_STUDENT",
  "message": "指定用户不是本机构的学生成员"
}
```

#### DELETE `/api/v1/teaching/classes/{class_id}/students/{user_id}`

**角色**：`institution_admin | teacher`（teacher 仅限自己班级）

移除学生。

```json
// 响应 200
{ /* 更新后的 class 对象 */ }
```

---

### 3.3 文章单元

#### POST `/api/v1/teaching/classes/{class_id}/articles`

**角色**：`teacher`（仅限自己班级）

创建文章单元，初始 `status = "draft"`。

```json
// 请求
{
  "title": "Lesson 1: A Private Conversation",
  "body": "Last week I went to the theatre...",
  "source_note": "新概念英语第二册第1课，已获授权",
  "lesson_date": "2026-07-26"
}

// 响应 201
{
  "id": "uuid",
  "institution_id": "uuid",
  "class_id": "uuid",
  "title": "Lesson 1: A Private Conversation",
  "body": "Last week I went to the theatre...",
  "source_note": "新概念英语第二册第1课，已获授权",
  "lesson_date": "2026-07-26",
  "teacher_user_id": "uuid",
  "status": "draft",
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T10:00:00Z"
}
```

#### GET `/api/v1/teaching/classes/{class_id}/articles?page=1&page_size=20&status=draft`

**角色**：`teacher | student`（学生只读 `status = confirmed`，且仅限本人所在班级）

列表不返回 `body` 全文，只返回摘要（前 120 字符）。

```json
// 响应 200
{
  "items": [
    {
      "id": "uuid",
      "class_id": "uuid",
      "title": "Lesson 1: A Private Conversation",
      "body_preview": "Last week I went to the theatre. I had a very good seat...",
      "source_note": "新概念英语第二册第1课，已获授权",
      "lesson_date": "2026-07-26",
      "status": "draft",
      "created_at": "2026-07-25T10:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

#### GET `/api/v1/teaching/articles/{article_id}`

**角色**：`teacher | student`（学生仅限 `status = confirmed` 且为本班文章）

返回文章全文及教学片段。

```json
// 响应 200
{
  "id": "uuid",
  "institution_id": "uuid",
  "class_id": "uuid",
  "title": "Lesson 1: A Private Conversation",
  "body": "Last week I went to the theatre...",
  "source_note": "新概念英语第二册第1课，已获授权",
  "lesson_date": "2026-07-26",
  "teacher_user_id": "uuid",
  "status": "confirmed",
  "segments": [
    {
      "id": "uuid",
      "segment_type": "paragraph",
      "content": "Last week I went to the theatre.",
      "sort_order": 1,
      "ai_generated": false,
      "teacher_confirmed": true,
      "created_at": "2026-07-25T10:05:00Z"
    },
    {
      "id": "uuid",
      "segment_type": "key_sentence",
      "content": "I had a very good seat.",
      "sort_order": 2,
      "ai_generated": true,
      "teacher_confirmed": true,
      "created_at": "2026-07-25T10:05:00Z"
    }
  ],
  "created_at": "2026-07-25T10:00:00Z",
  "updated_at": "2026-07-25T12:00:00Z"
}
```

#### PUT `/api/v1/teaching/articles/{article_id}`

**角色**：`teacher`（仅限自己班级的文章）

编辑文章正文、确认教学重点或更新 `status`。

```json
// 请求
{
  "title": "Lesson 1: A Private Conversation (修订)",
  "body": "Last week I went to the theatre...",
  "source_note": "新概念英语第二册第1课，已获授权",
  "status": "confirmed"
}

// 响应 200
{ /* 更新后的 article 对象 */ }
```

校验：`status` 从 `draft` 切到 `confirmed` 时，必须至少存在一个 `teacher_confirmed = true` 的 segment。

---

### 3.4 文章片段

#### PUT `/api/v1/teaching/articles/{article_id}/segments`

**角色**：`teacher`（仅限自己班级的文章）

批量替换全部片段。请求体为 segments 数组，覆盖该文章所有现有片段。

```json
// 请求
{
  "segments": [
    {
      "id": "uuid",
      "segment_type": "key_sentence",
      "content": "I had a very good seat.",
      "context_before": null,
      "context_after": "The play was very interesting.",
      "sort_order": 2,
      "teacher_confirmed": true
    },
    {
      "id": "uuid",
      "segment_type": "vocabulary",
      "content": "theatre",
      "context_before": null,
      "context_after": null,
      "sort_order": 3,
      "teacher_confirmed": true
    }
  ]
}

// 响应 200
{
  "article_id": "uuid",
  "segments": [ /* 更新后的全部 segment 对象列表 */ ]
}
```

---

### 3.5 课堂

#### POST `/api/v1/teaching/articles/{article_id}/lessons`

**角色**：`teacher`（仅限自己班级的文章）

为一篇已确认的文章启动课堂。

前置条件：`article.status == "confirmed"`。同一篇文章同一班级不能有 >1 个 `in_progress` 课堂。

```json
// 请求
{
  "lesson_date": "2026-07-26"
}

// 响应 201
{
  "id": "uuid",
  "institution_id": "uuid",
  "class_id": "uuid",
  "article_id": "uuid",
  "teacher_user_id": "uuid",
  "lesson_date": "2026-07-26",
  "status": "in_progress",
  "started_at": "2026-07-26T08:00:00Z",
  "ended_at": null,
  "created_at": "2026-07-26T08:00:00Z",
  "updated_at": "2026-07-26T08:00:00Z"
}
```

#### GET `/api/v1/teaching/lessons/{lesson_id}`

**角色**：`teacher | student`（学生仅限本人所在班级的课堂）

```json
// 响应 200
{ /* lesson 对象，同上 */ }
```

#### PUT `/api/v1/teaching/lessons/{lesson_id}`

**角色**：`teacher`（仅限自己课堂）

结束课堂。

```json
// 请求
{
  "status": "completed"
}

// 响应 200
{
  "id": "uuid",
  "status": "completed",
  "ended_at": "2026-07-26T09:30:00Z"
  /* ...其余字段 */
}
```

课堂结束时，后端根据全部抽背证据异步（或同步）生成复习项目。

#### GET `/api/v1/teaching/classes/{class_id}/lessons?page=1&page_size=20`

**角色**：`teacher | student`

班级下所有课堂（学生只返回本人所在班级的课堂）。

```json
// 响应 200
{
  "items": [
    {
      "id": "uuid",
      "class_id": "uuid",
      "article_id": "uuid",
      "article_title": "Lesson 1: A Private Conversation",
      "teacher_user_id": "uuid",
      "lesson_date": "2026-07-26",
      "status": "completed",
      "started_at": "2026-07-26T08:00:00Z",
      "ended_at": null,
      "created_at": "2026-07-26T08:00:00Z"
    }
  ],
  "total": 3,
  "page": 1,
  "page_size": 20
}
```

#### GET `/api/v1/teaching/lessons/{lesson_id}/status`

**角色**：`teacher`（仅限自己课堂）

返回课堂中每位学生的检查状态快照，用于本课控制台展示。学生不可访问此端点。

```json
// 响应 200
{
  "lesson_id": "uuid",
  "lesson_status": "in_progress",
  "total_segments": 8,
  "student_statuses": [
    {
      "student_user_id": "uuid",
      "student_name": "张三",
      "checked_count": 3,
      "total_segments": 8,
      "last_result": "fluent",
      "needs_retry": false
    },
    {
      "student_user_id": "uuid",
      "student_name": "李四",
      "checked_count": 0,
      "total_segments": 8,
      "last_result": null,
      "needs_retry": false
    },
    {
      "student_user_id": "uuid",
      "student_name": "王五",
      "checked_count": 5,
      "total_segments": 8,
      "last_result": "retry_required",
      "needs_retry": true
    }
  ]
}
```

---

### 3.6 抽背证据

#### POST `/api/v1/teaching/lessons/{lesson_id}/evidences`

**角色**：`teacher`（仅限自己课堂）

记录一次当面抽背结果。`student_user_id` 必须是本班已注册学生。

```json
// 请求
{
  "student_user_id": "uuid",
  "segment_id": "uuid",
  "result": "hesitant",
  "teacher_note": "提示了开头两个词后完成"
}

// 响应 201
{
  "id": "uuid",
  "institution_id": "uuid",
  "lesson_id": "uuid",
  "student_user_id": "uuid",
  "segment_id": "uuid",
  "result": "hesitant",
  "teacher_note": "提示了开头两个词后完成",
  "recorded_at": "2026-07-26T08:35:00Z"
}
```

校验：
- `result` 必须是四个枚举值之一。
- `teacher_note` 最大 500 字符，可选（可为 `null`）。
- 同一课堂中，同一学生对同一片段已有一条证据时，新记录覆盖旧记录（幂等）。
- `student_user_id` 必须属于该课堂对应班级的学生列表。

#### GET `/api/v1/teaching/lessons/{lesson_id}/evidences?page=1&page_size=50&student_user_id=uuid`

**角色**：`teacher | student`
- `teacher`：可查看课堂全部证据。
- `student`：只返回 `student_user_id` 等于本人的记录。

```json
// 响应 200
{
  "items": [
    {
      "id": "uuid",
      "institution_id": "uuid",
      "lesson_id": "uuid",
      "student_user_id": "uuid",
      "segment_id": "uuid",
      "student_name": "张三",
      "segment_content": "I had a very good seat.",
      "segment_type": "key_sentence",
      "result": "hesitant",
      "teacher_note": "提示了开头两个词后完成",
      "recorded_at": "2026-07-26T08:35:00Z"
    }
  ],
  "total": 42,
  "page": 1,
  "page_size": 50
}
```

#### GET `/api/v1/teaching/evidences/{evidence_id}`

**角色**：`teacher | student`（学生仅限本人证据）

单条证据详情。

---

### 3.7 复习项目

#### GET `/api/v1/teaching/students/me/reviews?status=pending&page=1&page_size=20`

**角色**：`student`

当前学生的待复习列表。

```json
// 响应 200
{
  "items": [
    {
      "id": "uuid",
      "student_user_id": "uuid",
      "segment_id": "uuid",
      "segment_content": "I had a very good seat.",
      "segment_type": "key_sentence",
      "evidence_id": "uuid",
      "evidence_result": "hesitant",
      "article_title": "Lesson 1: A Private Conversation",
      "article_id": "uuid",
      "review_type": "cloze",
      "status": "pending",
      "due_date": "2026-07-27",
      "completed_at": null,
      "created_at": "2026-07-26T09:00:00Z"
    }
  ],
  "total": 5,
  "page": 1,
  "page_size": 20
}
```

#### GET `/api/v1/teaching/classes/{class_id}/reviews?page=1&page_size=20`

**角色**：`teacher`（仅限自己班级）

班级全部复习项目汇总（不强制按学生筛选，但前端可按 `student_user_id` 分组展示）。

#### PUT `/api/v1/teaching/reviews/{review_id}`

**角色**：`student`（仅限本人的复习项目）

提交复习完成状态。

```json
// 请求
{
  "status": "completed"
}

// 响应 200
{
  "id": "uuid",
  "status": "completed",
  "completed_at": "2026-07-27T20:00:00Z"
  /* ...其余字段 */
}
```

校验：`status` 只能设为 `completed`（学生无权设为其他值；系统可自动产生 `retry`）。

---

### 3.8 课后简报

#### GET `/api/v1/teaching/lessons/{lesson_id}/brief`

**角色**：`teacher`（仅限自己课堂）

本期课堂的汇总简报，包含全班抽背统计、问题段落、每生概况和家长简报草稿。

```json
// 响应 200
{
  "lesson_id": "uuid",
  "class_id": "uuid",
  "article_title": "Lesson 1: A Private Conversation",
  "lesson_date": "2026-07-26",
  "checked_student_count": 6,
  "unchecked_student_ids": ["uuid", "uuid"],
  "total_evidences": 42,
  "result_distribution": {
    "fluent": 18,
    "hesitant": 14,
    "omitted": 7,
    "retry_required": 3
  },
  "top_problem_segments": [
    {
      "segment_id": "uuid",
      "content": "I looked at the man and the woman angrily.",
      "retry_count": 3
    }
  ],
  "student_summaries": [
    {
      "student_user_id": "uuid",
      "student_name": "张三",
      "evidences_recorded": 6,
      "pending_review_count": 4,
      "retry_review_count": 1
    }
  ],
  "parent_draft": "尊敬的家长：...",
  "generated_at": "2026-07-26T09:30:00Z"
}
```

---

### 3.9 抽背建议

#### GET `/api/v1/teaching/lessons/{lesson_id}/suggestions?strategy=unchecked_first`

**角色**：`teacher`（仅限自己课堂）

返回建议的下一个抽背目标（学生 + 片段）。

| Query 参数 | 类型 | 说明 |
| --- | --- | --- |
| `strategy` | enum | `unchecked_first | retry_first | random` |

```json
// 响应 200
{
  "suggestions": [
    {
      "student_user_id": "uuid",
      "student_name": "李四",
      "segment_id": "uuid",
      "segment_content": "I had a very good seat.",
      "segment_type": "key_sentence",
      "reason": "该学生尚未被检查此片段"
    }
  ],
  "strategy": "unchecked_first",
  "total_remaining": 12
}
```

---

## 4. 权限矩阵

### 4.1 角色对照

| 本文角色名 | 来源 | 说明 |
| --- | --- | --- |
| `platform_admin` | 全局 `role == "admin"`（产品术语，不新增枚举值） | 平台管理员，可创建机构 |
| `institution_admin` | InstitutionMembership | 机构管理员 |
| `teacher` | InstitutionMembership | 教师 |
| `student` | InstitutionMembership | 学生 |

### 4.2 操作权限表

| 操作 | platform_admin | institution_admin | teacher | student |
| --- | --- | --- | --- | --- |
| 创建机构 | 是 | 否 | 否 | 否 |
| 查看/编辑机构信息 | 否 | 是（本机构） | 是（本机构，只读） | 是（本机构，只读） |
| 管理机构成员（添加/移除/列表） | 否 | 是（本机构） | 是（只读列表） | 否 |
| 创建班级 | 否 | 是（可指定老师） | 是（仅自己任教） | 否 |
| 编辑班级 | 否 | 是（本机构） | 是（自己班级） | 否 |
| 查看班级详情（含学生列表） | 否 | 是（本机构） | 是（自己班级） | 否 |
| 查看班级最小信息 | 否 | 是（本机构） | 是（自己班级） | 是（仅本人班级） |
| 添加/移除学生 | 否 | 是（本机构） | 是（自己班级） | 否 |
| 创建/编辑文章 | 否 | 否 | 是（自己班级） | 否 |
| 查看文章 | 否 | 否 | 是（自己班级） | 是（本班已确认） |
| 编辑文章片段 | 否 | 否 | 是（自己班级） | 否 |
| 查看文章片段 | 否 | 否 | 是（自己班级） | 是（本班已确认） |
| 启动/结束课堂 | 否 | 否 | 是（自己班级） | 否 |
| 查看课堂状态（学生检查进度） | 否 | 否 | 是（自己课堂） | 否 |
| 记录抽背证据 | 否 | 否 | 是（自己课堂） | 否 |
| 查看抽背证据 | 否 | 否（仅统计数） | 是（自己课堂全部） | 是（仅本人） |
| 查看/提交复习项目 | 否 | 否 | 是（班级汇总） | 是（仅本人） |
| 查看课后简报 | 否 | 否（仅完成率指标） | 是（自己班级） | 否 |
| 查看班级汇总指标 | 否 | 是（不含正文/备注） | 是（自己班级） | 否 |

### 4.3 通用隔离规则

- 所有数据按 `institution_id` 隔离。跨机构访问一律返回 403。
- 学生永远无法读取其他学生的 `student_user_id`、姓名、抽背证据或复习状态。
- `institution_admin` 读取班级/课堂汇总时，不返回 `body`、`teacher_note` 字段。
- `teacher_user_id` 必须对应本机构 `institution_role = "teacher"` 的成员。
- 班级添加学生时，`user_id` 必须对应本机构 `institution_role = "student"` 的成员。

---

## 5. 错误码

| HTTP 状态码 | error 代码 | 说明 |
| --- | --- | --- |
| 400 | `VALIDATION_ERROR` | 请求字段校验失败 |
| 401 | `UNAUTHORIZED` | 未登录或 token 无效 |
| 403 | `FORBIDDEN` | 角色无权限或跨机构访问 |
| 403 | `NOT_CLASS_MEMBER` | 学生不在该班级 |
| 403 | `TEACHER_MISMATCH` | 教师试图为其他教师创建班级 |
| 403 | `NOT_INSTITUTION_TEACHER` | 指定 user 不是本机构教师角色成员 |
| 403 | `NOT_INSTITUTION_STUDENT` | 指定 user 不是本机构学生角色成员 |
| 403 | `USER_NOT_IN_SCOPE` | user 无法加入此机构 |
| 403 | `CROSS_INSTITUTION_USER` | 跨机构 user_id 被拒绝 |
| 404 | `NOT_FOUND` | 实体不存在 |
| 409 | `CLASS_FULL` | 班级已达最大人数 |
| 409 | `ARTICLE_NOT_CONFIRMED` | 文章未确认，不能启动课堂 |
| 409 | `LESSON_ALREADY_ACTIVE` | 该文章已有进行中的课堂 |
| 409 | `MEMBERSHIP_ALREADY_EXISTS` | 该用户已是本机构成员 |
| 409 | `MEMBER_IS_SOLE_TEACHER` | 该教师是某班级唯一任课老师，无法移除 |
| 422 | `INVALID_STATUS_TRANSITION` | 状态流转非法（如已完成课堂记录新证据） |

错误响应体：

```json
{
  "error": "CLASS_FULL",
  "message": "班级已达最大人数 8 人"
}
```

---

## 6. Mock 响应样例

以下样例供前端独立开发使用。字段名和结构与真实 API 完全一致。

### 6.1 机构成员列表（institution_admin）

```
GET /api/v1/teaching/institutions/uuid-001/members
```

```json
{
  "items": [
    {
      "id": "mem-001-0001-0000",
      "institution_id": "uuid-001",
      "user_id": "t001",
      "user_name": "王老师",
      "institution_role": "teacher",
      "created_at": "2026-07-01T00:00:00Z"
    },
    {
      "id": "mem-002-0001-0000",
      "institution_id": "uuid-001",
      "user_id": "a001",
      "user_name": "李校长",
      "institution_role": "institution_admin",
      "created_at": "2026-07-01T00:00:00Z"
    },
    {
      "id": "mem-003-0001-0000",
      "institution_id": "uuid-001",
      "user_id": "s001",
      "user_name": "张三",
      "institution_role": "student",
      "created_at": "2026-07-10T00:00:00Z"
    }
  ],
  "total": 3,
  "page": 1,
  "page_size": 50
}
```

### 6.2 班级列表（Teacher 视角，含 student_user_ids）

```
GET /api/v1/teaching/institutions/uuid-001/classes
```

```json
{
  "items": [
    {
      "id": "c001-0001-0001-0000",
      "institution_id": "uuid-001",
      "name": "初二英语A班",
      "grade_label": "八年级",
      "teacher_user_id": "t001",
      "student_user_ids": ["s001", "s002", "s003", "s004", "s005", "s006"],
      "max_students": 8,
      "created_at": "2026-07-10T00:00:00Z",
      "updated_at": "2026-07-20T10:00:00Z"
    },
    {
      "id": "c002-0001-0001-0000",
      "institution_id": "uuid-001",
      "name": "初一英语B班",
      "grade_label": "七年级",
      "teacher_user_id": "t002",
      "student_user_ids": ["s007", "s008", "s009", "s010", "s011"],
      "max_students": 8,
      "created_at": "2026-07-12T00:00:00Z",
      "updated_at": "2026-07-18T10:00:00Z"
    }
  ],
  "total": 2,
  "page": 1,
  "page_size": 20
}
```

### 6.3 班级最小信息（Student 视角）

```
GET /api/v1/teaching/classes/c001-0001-0001-0000/me
```

```json
{
  "id": "c001-0001-0001-0000",
  "institution_id": "uuid-001",
  "name": "初二英语A班",
  "grade_label": "八年级",
  "teacher_name": "王老师",
  "my_role": "student",
  "created_at": "2026-07-10T00:00:00Z"
}
```

### 6.4 课堂控制台状态（Teacher 专属）

```
GET /api/v1/teaching/lessons/l001-0001-0001-0000/status
```

```json
{
  "lesson_id": "l001-0001-0001-0000",
  "lesson_status": "in_progress",
  "total_segments": 8,
  "student_statuses": [
    {
      "student_user_id": "s001",
      "student_name": "张三",
      "checked_count": 6,
      "total_segments": 8,
      "last_result": "fluent",
      "needs_retry": false
    },
    {
      "student_user_id": "s002",
      "student_name": "李四",
      "checked_count": 2,
      "total_segments": 8,
      "last_result": "hesitant",
      "needs_retry": false
    },
    {
      "student_user_id": "s003",
      "student_name": "王五",
      "checked_count": 5,
      "total_segments": 8,
      "last_result": "retry_required",
      "needs_retry": true
    },
    {
      "student_user_id": "s004",
      "student_name": "赵六",
      "checked_count": 0,
      "total_segments": 8,
      "last_result": null,
      "needs_retry": false
    },
    {
      "student_user_id": "s005",
      "student_name": "钱七",
      "checked_count": 8,
      "total_segments": 8,
      "last_result": "fluent",
      "needs_retry": false
    },
    {
      "student_user_id": "s006",
      "student_name": "孙八",
      "checked_count": 3,
      "total_segments": 8,
      "last_result": "omitted",
      "needs_retry": false
    }
  ]
}
```

### 6.5 抽背建议

```
GET /api/v1/teaching/lessons/l001-0001-0001-0000/suggestions?strategy=unchecked_first
```

```json
{
  "suggestions": [
    {
      "student_user_id": "s004",
      "student_name": "赵六",
      "segment_id": "seg003-0001-0001-0001",
      "segment_content": "I had a very good seat.",
      "segment_type": "key_sentence",
      "reason": "该学生尚未被检查此片段"
    },
    {
      "student_user_id": "s002",
      "student_name": "李四",
      "segment_id": "seg005-0001-0001-0001",
      "segment_content": "I looked at the man and the woman angrily.",
      "segment_type": "key_sentence",
      "reason": "该学生尚未被检查此片段"
    }
  ],
  "strategy": "unchecked_first",
  "total_remaining": 12
}
```

### 6.6 记录抽背结果

```
POST /api/v1/teaching/lessons/l001-0001-0001-0000/evidences
```

```json
// 请求
{
  "student_user_id": "s001",
  "segment_id": "seg003-0001-0001-0001",
  "result": "fluent",
  "teacher_note": null
}

// 响应 201
{
  "id": "ev001-0002-0003-0004",
  "institution_id": "uuid-001",
  "lesson_id": "l001-0001-0001-0000",
  "student_user_id": "s001",
  "segment_id": "seg003-0001-0001-0001",
  "result": "fluent",
  "teacher_note": null,
  "recorded_at": "2026-07-26T08:35:12Z"
}
```

### 6.7 学生待复习列表

```
GET /api/v1/teaching/students/me/reviews?status=pending
```

```json
{
  "items": [
    {
      "id": "r001-0001-0001-0000",
      "student_user_id": "s001",
      "segment_id": "seg005-0001-0001-0001",
      "segment_content": "I looked at the man and the woman angrily.",
      "segment_type": "key_sentence",
      "evidence_id": "ev003-0001-0001-0000",
      "evidence_result": "hesitant",
      "article_title": "Lesson 1: A Private Conversation",
      "article_id": "a001-0001-0001-0000",
      "review_type": "cloze",
      "status": "pending",
      "due_date": "2026-07-27",
      "completed_at": null,
      "created_at": "2026-07-26T09:00:00Z"
    },
    {
      "id": "r002-0001-0001-0000",
      "student_user_id": "s001",
      "segment_id": "seg008-0001-0001-0001",
      "segment_content": "It's none of your business.",
      "segment_type": "key_sentence",
      "evidence_id": "ev007-0001-0001-0000",
      "evidence_result": "retry_required",
      "article_title": "Lesson 1: A Private Conversation",
      "article_id": "a001-0001-0001-0000",
      "review_type": "recall",
      "status": "pending",
      "due_date": "2026-07-27",
      "completed_at": null,
      "created_at": "2026-07-26T09:00:00Z"
    }
  ],
  "total": 2,
  "page": 1,
  "page_size": 20
}
```

### 6.8 课后简报

```
GET /api/v1/teaching/lessons/l001-0001-0001-0000/brief
```

```json
{
  "lesson_id": "l001-0001-0001-0000",
  "class_id": "c001-0001-0001-0000",
  "article_title": "Lesson 1: A Private Conversation",
  "lesson_date": "2026-07-26",
  "checked_student_count": 6,
  "unchecked_student_ids": [],
  "total_evidences": 42,
  "result_distribution": {
    "fluent": 18,
    "hesitant": 14,
    "omitted": 7,
    "retry_required": 3
  },
  "top_problem_segments": [
    {
      "segment_id": "seg008-0001-0001-0001",
      "content": "It's none of your business.",
      "retry_count": 3
    },
    {
      "segment_id": "seg005-0001-0001-0001",
      "content": "I looked at the man and the woman angrily.",
      "retry_count": 2
    }
  ],
  "student_summaries": [
    {
      "student_user_id": "s001",
      "student_name": "张三",
      "evidences_recorded": 8,
      "pending_review_count": 1,
      "retry_review_count": 0
    },
    {
      "student_user_id": "s002",
      "student_name": "李四",
      "evidences_recorded": 7,
      "pending_review_count": 3,
      "retry_review_count": 1
    },
    {
      "student_user_id": "s003",
      "student_name": "王五",
      "evidences_recorded": 6,
      "pending_review_count": 4,
      "retry_review_count": 2
    }
  ],
  "parent_draft": "尊敬的家长：您好！本周英语课我们学习了《A Private Conversation》一文。全班6名同学完成了课堂背诵检查，其中3位同学表现优秀。...",
  "generated_at": "2026-07-26T09:30:00Z"
}
```

---

## 7. 附录：完整 API 路径索引

| 方法 | 路径 | 角色 |
| --- | --- | --- |
| POST | `/api/v1/teaching/institutions` | platform_admin |
| GET | `/api/v1/teaching/institutions/{inst_id}` | institution_admin, teacher, student |
| PUT | `/api/v1/teaching/institutions/{inst_id}` | institution_admin |
| POST | `/api/v1/teaching/institutions/{inst_id}/members` | institution_admin |
| DELETE | `/api/v1/teaching/institutions/{inst_id}/members/{user_id}` | institution_admin |
| GET | `/api/v1/teaching/institutions/{inst_id}/members` | institution_admin, teacher |
| POST | `/api/v1/teaching/institutions/{inst_id}/classes` | institution_admin, teacher |
| GET | `/api/v1/teaching/institutions/{inst_id}/classes` | institution_admin, teacher |
| GET | `/api/v1/teaching/classes/{class_id}` | institution_admin, teacher |
| GET | `/api/v1/teaching/classes/{class_id}/me` | student |
| PUT | `/api/v1/teaching/classes/{class_id}` | institution_admin, teacher |
| POST | `/api/v1/teaching/classes/{class_id}/students` | institution_admin, teacher |
| DELETE | `/api/v1/teaching/classes/{class_id}/students/{user_id}` | institution_admin, teacher |
| POST | `/api/v1/teaching/classes/{class_id}/articles` | teacher |
| GET | `/api/v1/teaching/classes/{class_id}/articles` | teacher, student |
| GET | `/api/v1/teaching/articles/{article_id}` | teacher, student |
| POST | `/api/v1/teaching/articles/{article_id}/analysis` | teacher（任课老师） |
| PUT | `/api/v1/teaching/articles/{article_id}` | teacher |
| PUT | `/api/v1/teaching/articles/{article_id}/segments` | teacher |
| POST | `/api/v1/teaching/articles/{article_id}/lessons` | teacher |
| GET | `/api/v1/teaching/lessons/{lesson_id}` | teacher, student |
| PUT | `/api/v1/teaching/lessons/{lesson_id}` | teacher |
| GET | `/api/v1/teaching/classes/{class_id}/lessons` | teacher, student |
| GET | `/api/v1/teaching/lessons/{lesson_id}/status` | teacher |
| POST | `/api/v1/teaching/lessons/{lesson_id}/evidences` | teacher |
| GET | `/api/v1/teaching/lessons/{lesson_id}/evidences` | teacher, student |
| GET | `/api/v1/teaching/evidences/{evidence_id}` | teacher, student |
| GET | `/api/v1/teaching/students/me/reviews` | student |
| GET | `/api/v1/teaching/classes/{class_id}/reviews` | teacher |
| PUT | `/api/v1/teaching/reviews/{review_id}` | student |
| GET | `/api/v1/teaching/lessons/{lesson_id}/brief` | teacher |
| GET | `/api/v1/teaching/lessons/{lesson_id}/suggestions` | teacher |
| GET | `/api/v1/teaching/me/context` | teacher, student, institution_admin |

共 33 个端点（新增：bootstrap 机构创建 + 3 个成员管理端点 + 班级 /me 端点 + 用户教学上下文端点 + 文章 AI 草稿端点；原 25 个）。

---

## 7.10 当前用户教学上下文

### GET `/api/v1/teaching/me/context`

**角色**：`institution_admin | teacher | student`（任意已认证用户）

返回当前用户的完整教学上下文：成员关系 + 关联班级。用于教师端和学生端初始化。

```json
// 响应 200
{
  "memberships": [
    {
      "institution_id": "uuid",
      "institution_name": "阳光英语培训中心",
      "institution_role": "teacher"
    }
  ],
  "classes": [
    {
      "id": "uuid",
      "institution_id": "uuid",
      "name": "初二英语A班",
      "grade_label": "八年级",
      "my_role": "teacher",
      "student_count": 6
    }
  ]
}
```

**规则：**
- `teacher` 只返回自己任教的班级。
- `student` 只返回自己加入的班级。
- `institution_admin` 返回本机构全部班级，但仅含 `student_count`，不返回学生姓名、ID、文章正文、抽背记录或备注。
- 无成员关系时返回 200 和空数组（`{"memberships": [], "classes": []}`）。

## 7.11 文章 AI 教学草稿

### POST `/api/v1/teaching/articles/{article_id}/analysis`

任课老师提交年级和课堂目标，后端从文章记录读取正文，调用 `ArticleAssistant` 返回待确认草稿。
结果不写入正式片段；老师确认后由前端调用片段更新和文章确认接口。未配置模型返回 503，模型返回非法内容返回 502。

---

## 8. 修订记录

| 日期 | 变更 |
| --- | --- |
| 2026-07-25 | 初版：7 实体、25 端点、4 角色权限 |
| 2026-07-25 | 修订 1：路径升级到 `/api/v1/teaching`；新增 InstitutionMembership 实体与机构角色模型；修复班级详情学生隐私泄漏（新增 `/classes/{id}/me`）；修复班级创建越权（teacher_user_id 由 auth 确定）；新增 bootstrap 机构创建 API；新增机构成员管理 API；权限矩阵改为 4 角色 × platform_admin 隔离；新增 5 个错误码；端点总数 25 → 31 |
| 2026-07-26 | 修订 2：新增 `GET /me/context` 用户教学上下文接口；teacher/student/institution_admin 均可用；端点总数 31 → 32 |
| 2026-07-26 | 修订 3：新增文章 AI 教学草稿端点；仅任课老师可用，结果需老师确认后写入；端点总数 32 → 33 |
