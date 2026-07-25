import { apiUrl, apiFetch } from "./api";

export interface ModuleInit {
  id: string;
  name: string;
  order: number;
  pass_threshold?: number;
  knowledge_points: {
    id: string;
    name: string;
    type: string;
    module_id: string;
  }[];
}

export interface LearningKnowledgePoint {
  id: string;
  name: string;
  type: string;
}

export interface LearningModule {
  id: string;
  name: string;
  order: number;
  pass_threshold: number;
  knowledge_points: LearningKnowledgePoint[];
}

export interface ProgressDetail {
  book_id: string;
  modules: LearningModule[];
  mastery_levels: Record<string, number>;
  current_module_id?: string;
  current_stage?: string;
  diagnostic?: unknown;
}

/** 一条 K12 学习路径的目标语境；不包含未经授权的教材或课标声明。 */
export interface LearningContext {
  education_stage: string;
  grade: string;
  subject: string;
  learning_goal: string;
  source?: string;
}

export interface LearningReport {
  book_id: string;
  context: LearningContext;
  summary: {
    total_objectives: number;
    mastered_objectives: number;
    learning_objectives: number;
    new_objectives: number;
    due_reviews: number;
    active_error_records: number;
    complete: boolean;
  };
  next: NextStep;
  needs_attention: Array<{
    id: string;
    name: string;
    type: string;
    status: ObjectiveStatus;
    mastery: number;
  }>;
}

/** 管理员端学习监管的最小匿名指标，不含路径详情或学生作答。 */
export interface AdminLearningOverview {
  totals: {
    students: number;
    active_paths: number;
    objectives: number;
    mastered_objectives: number;
    due_reviews: number;
    active_error_records: number;
  };
  students: [];
}

export async function fetchProgress(bookId: string): Promise<ProgressDetail> {
  const res = await apiFetch(apiUrl(`/api/v1/learning/progress/${bookId}`));
  if (!res.ok) throw new Error(`Failed to fetch progress: ${res.status}`);
  return res.json() as Promise<ProgressDetail>;
}

export async function initModules(bookId: string, modules: ModuleInit[]) {
  const res = await apiFetch(
    apiUrl(`/api/v1/learning/progress/${bookId}/init-modules`),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ modules }),
    },
  );
  if (!res.ok) throw new Error(`Failed to init modules: ${res.status}`);
  return res.json();
}

// ── Mastery map (the dashboard view) ──────────────────────────────────────
// Mirrors deeptutor/learning/policy.py map_summary + next_objective.

export type ObjectiveStatus = "new" | "learning" | "mastered";

export interface MapKnowledgePoint {
  id: string;
  name: string;
  type: string;
  status: ObjectiveStatus;
  mastery: number;
}

export interface MapModule {
  id: string;
  name: string;
  order: number;
  mastered: number;
  total: number;
  knowledge_points: MapKnowledgePoint[];
}

export interface MasteryMap {
  counts: { mastered: number; learning: number; new: number; total: number };
  due_reviews: number;
  complete: boolean;
  modules: MapModule[];
}

export interface NextStep {
  action: string;
  knowledge_point_name: string;
  knowledge_point_type: string;
  status: string;
  mastery: number;
  threshold: number;
  reason: string;
}

export interface MasteryMapResult {
  book_id: string;
  next: NextStep;
  map: MasteryMap;
}

export async function fetchMasteryMap(
  pathId: string,
): Promise<MasteryMapResult> {
  const res = await apiFetch(
    apiUrl(`/api/v1/learning/progress/${encodeURIComponent(pathId)}/map`),
  );
  if (!res.ok) throw new Error(`Failed to fetch mastery map: ${res.status}`);
  return res.json() as Promise<MasteryMapResult>;
}

export interface ProgressSummary {
  book_id: string;
  name: string;
  modules_count: number;
  kp_count: number;
  current_stage: string;
  avg_mastery_pct: number;
  updated_at: number;
}

export interface ProgressListResult {
  summaries: ProgressSummary[];
  errors: { book_id: string; error: string }[];
}

export async function fetchAllProgress(): Promise<ProgressListResult> {
  const res = await apiFetch(apiUrl("/api/v1/learning/progress"));
  if (!res.ok) throw new Error(`Failed to fetch all progress: ${res.status}`);
  return res.json();
}

export async function deleteProgress(bookId: string) {
  const res = await apiFetch(
    apiUrl(`/api/v1/learning/progress/${encodeURIComponent(bookId)}`),
    { method: "DELETE" },
  );
  if (!res.ok) throw new Error(`Failed to delete progress: ${res.status}`);
  return res.json();
}

export async function redoProgress(bookId: string) {
  const res = await apiFetch(
    apiUrl(`/api/v1/learning/progress/${encodeURIComponent(bookId)}/redo`),
    { method: "POST" },
  );
  if (!res.ok) throw new Error(`Failed to redo progress: ${res.status}`);
  return res.json();
}

export async function importFromBook(
  bookId: string,
  chapters: { title: string; knowledge_points: string[] }[],
) {
  const res = await apiFetch(
    apiUrl(
      `/api/v1/learning/progress/${encodeURIComponent(bookId)}/import-from-book`,
    ),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chapters }),
    },
  );
  if (!res.ok) throw new Error(`Failed to import from book: ${res.status}`);
  return res.json();
}

export async function updateLearningContext(
  bookId: string,
  context: Omit<LearningContext, "source">,
): Promise<{ status: string; context: LearningContext }> {
  const res = await apiFetch(
    apiUrl(`/api/v1/learning/progress/${encodeURIComponent(bookId)}/context`),
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(context),
    },
  );
  if (!res.ok) throw new Error(`Failed to update learning context: ${res.status}`);
  return res.json();
}

export async function fetchLearningReport(bookId: string): Promise<LearningReport> {
  const res = await apiFetch(
    apiUrl(`/api/v1/learning/progress/${encodeURIComponent(bookId)}/report`),
  );
  if (!res.ok) throw new Error(`Failed to fetch learning report: ${res.status}`);
  return res.json() as Promise<LearningReport>;
}

/** Marble 国际小学学习图谱中的可选学习主题。 */
export interface MarbleTopic {
  id: string;
  name: string;
  subject: string;
  type: string;
  description?: string;
}

/** Marble 图谱的学科摘要，用于创建学习路径时筛选主题。 */
export interface MarbleSubject {
  subject: string;
  topic_count: number;
}

export interface MarbleTopicsResult {
  topics: MarbleTopic[];
  catalog_notice: string;
}

interface MarbleSubjectsResult {
  subjects: MarbleSubject[];
}

export async function fetchMarbleSubjects(): Promise<MarbleSubject[]> {
  const res = await apiFetch(apiUrl("/api/v1/learning/catalogs/marble/subjects"));
  if (!res.ok) throw new Error(`Failed to fetch Marble subjects: ${res.status}`);
  const result = (await res.json()) as MarbleSubjectsResult;
  return result.subjects;
}

export async function searchMarbleTopics(
  query = "",
  subject = "",
  limit = 30,
): Promise<MarbleTopicsResult> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (query) params.set("query", query);
  if (subject) params.set("subject", subject);
  const res = await apiFetch(
    apiUrl(`/api/v1/learning/catalogs/marble/topics?${params.toString()}`),
  );
  if (!res.ok) throw new Error(`Failed to fetch Marble topics: ${res.status}`);
  return res.json() as Promise<MarbleTopicsResult>;
}

export async function importFromMarble(
  bookId: string,
  targetTopicIds: string[],
  includeSoft = false,
  context?: Pick<LearningContext, "education_stage" | "grade">,
): Promise<{
  status: string;
  catalog: string;
  catalog_notice: string;
  module_count: number;
  knowledge_point_count: number;
}> {
  const res = await apiFetch(
    apiUrl(
      `/api/v1/learning/progress/${encodeURIComponent(bookId)}/import-from-marble`,
    ),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target_topic_ids: targetTopicIds,
        include_soft: includeSoft,
        ...(context ?? {}),
      }),
    },
  );
  if (!res.ok) throw new Error(`Failed to import from Marble: ${res.status}`);
  return res.json();
}

export async function fetchAdminLearningOverview(): Promise<AdminLearningOverview> {
  const res = await apiFetch(apiUrl("/api/v1/learning/admin/overview"));
  if (!res.ok) throw new Error(`Failed to fetch learning overview: ${res.status}`);
  return res.json() as Promise<AdminLearningOverview>;
}

export async function generateModulesFromNotebook(
  bookId: string,
  notebookId: string,
  records: { id: string; type: string; title: string; output: string }[],
): Promise<{ modules: ModuleInit[] }> {
  const res = await apiFetch(
    apiUrl(
      `/api/v1/learning/progress/${encodeURIComponent(bookId)}/generate-from-notebook`,
    ),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ notebook_id: notebookId, records }),
    },
  );
  if (!res.ok)
    throw new Error(`Failed to generate modules from notebook: ${res.status}`);
  return res.json();
}
