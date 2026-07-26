// 机构管理员的最小教学初始化 API 适配层。

import { apiFetch } from "./api";
import type { Class, Institution, InstitutionMember, InstitutionRole } from "./teaching-types";

const BASE = "/api/v1/teaching";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`${BASE}${path}`, init);
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    const message = payload?.detail?.message ?? payload?.detail ?? `请求失败 (${response.status})`;
    throw new Error(typeof message === "string" ? message : `请求失败 (${response.status})`);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function jsonInit(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export function createTeachingInstitution(name: string): Promise<Institution> {
  return requestJson<Institution>("/institutions", jsonInit({ name }));
}

export function addTeachingMember(
  institutionId: string,
  userId: string,
  institutionRole: InstitutionRole,
): Promise<InstitutionMember> {
  return requestJson<InstitutionMember>(
    `/institutions/${encodeURIComponent(institutionId)}/members`,
    jsonInit({ user_id: userId, institution_role: institutionRole }),
  );
}

export function createTeachingClass(
  institutionId: string,
  name: string,
  gradeLabel: string,
  teacherUserId: string,
): Promise<Class> {
  return requestJson<Class>(
    `/institutions/${encodeURIComponent(institutionId)}/classes`,
    jsonInit({ name, grade_label: gradeLabel, teacher_user_id: teacherUserId }),
  );
}

export function addStudentToTeachingClass(classId: string, userId: string): Promise<Class> {
  return requestJson<Class>(
    `/classes/${encodeURIComponent(classId)}/students`,
    jsonInit({ user_id: userId }),
  );
}
