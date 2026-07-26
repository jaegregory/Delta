"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, GraduationCap, Loader2 } from "lucide-react";
import { listUsers, type UserRecord } from "@/lib/admin-api";
import {
  addStudentToTeachingClass,
  addTeachingMember,
  createTeachingClass,
  createTeachingInstitution,
} from "@/lib/teaching-admin-api";

export default function AdminTeachingSetupPage() {
  const [users, setUsers] = useState<UserRecord[]>([]);
  const [loadingUsers, setLoadingUsers] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState<{ institutionId: string; classId: string } | null>(null);
  const [institutionName, setInstitutionName] = useState("阳光英语小班");
  const [className, setClassName] = useState("初中英语试用班");
  const [gradeLabel, setGradeLabel] = useState("七年级");
  const [teacherId, setTeacherId] = useState("");
  const [studentIds, setStudentIds] = useState<string[]>([]);

  useEffect(() => {
    listUsers()
      .then((items) => {
        const enabledUsers = items.filter((item) => !item.disabled);
        setUsers(enabledUsers);
        const firstTeacher = enabledUsers.find((item) => item.role === "user");
        if (firstTeacher) setTeacherId(firstTeacher.id);
      })
      .catch((cause) => setError(cause instanceof Error ? cause.message : "加载用户失败"))
      .finally(() => setLoadingUsers(false));
  }, []);

  const learners = useMemo(
    () => users.filter((user) => user.role === "user" && user.id !== teacherId),
    [teacherId, users],
  );

  function toggleStudent(userId: string) {
    setStudentIds((current) =>
      current.includes(userId)
        ? current.filter((id) => id !== userId)
        : [...current, userId],
    );
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!teacherId || !institutionName.trim() || !className.trim()) {
      setError("请填写机构、班级并选择任课老师。 ");
      return;
    }
    setSubmitting(true);
    setError("");
    setSuccess(null);
    try {
      const institution = await createTeachingInstitution(institutionName.trim());
      await addTeachingMember(institution.id, teacherId, "teacher");
      await Promise.all(studentIds.map((id) => addTeachingMember(institution.id, id, "student")));
      const teachingClass = await createTeachingClass(
        institution.id,
        className.trim(),
        gradeLabel.trim(),
        teacherId,
      );
      await Promise.all(studentIds.map((id) => addStudentToTeachingClass(teachingClass.id, id)));
      setSuccess({ institutionId: institution.id, classId: teachingClass.id });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "创建教学班失败");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-[var(--background)] px-4 py-10">
      <div className="mx-auto max-w-2xl">
        <Link href="/admin/users" className="mb-5 inline-flex items-center gap-1 text-sm text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
          <ArrowLeft size={16} /> 返回用户管理
        </Link>
        <div className="mb-6 flex items-start gap-3">
          <GraduationCap className="mt-1 h-6 w-6 text-[var(--primary)]" />
          <div>
            <h1 className="text-xl font-semibold text-[var(--foreground)]">教学班初始化</h1>
            <p className="mt-1 text-sm text-[var(--muted-foreground)]">为一次小班试用创建机构、任课老师和学生名单。</p>
          </div>
        </div>

        {error && <p className="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-600">{error}</p>}
        {success && (
          <div className="mb-4 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-700">
            <div className="flex items-center gap-2 font-medium"><CheckCircle2 size={16} /> 教学班创建成功</div>
            <p className="mt-1">现在可以让老师打开教师工作台准备文章：<Link className="underline" href="/teacher">打开教师工作台</Link></p>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-sm">
          <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">机构名称</span><input value={institutionName} onChange={(e) => setInstitutionName(e.target.value)} className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">班级名称</span><input value={className} onChange={(e) => setClassName(e.target.value)} className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label>
            <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">年级</span><input value={gradeLabel} onChange={(e) => setGradeLabel(e.target.value)} className="w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" /></label>
          </div>
          <label className="block text-sm"><span className="mb-1 block text-[var(--muted-foreground)]">任课老师</span><select value={teacherId} onChange={(e) => setTeacherId(e.target.value)} disabled={loadingUsers} className="w-full rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-2"><option value="">请选择老师</option>{users.filter((user) => user.role === "user").map((user) => <option key={user.id} value={user.id}>{user.username}</option>)}</select></label>
          <fieldset>
            <legend className="mb-2 text-sm text-[var(--muted-foreground)]">加入试用的学生（可多选）</legend>
            {loadingUsers ? <Loader2 className="h-4 w-4 animate-spin" /> : learners.length === 0 ? <p className="text-sm text-[var(--muted-foreground)]">请先在用户管理中创建学习者账号。</p> : <div className="grid gap-2 sm:grid-cols-2">{learners.map((user) => <label key={user.id} className="flex items-center gap-2 rounded-lg border border-[var(--border)] px-3 py-2 text-sm"><input type="checkbox" checked={studentIds.includes(user.id)} onChange={() => toggleStudent(user.id)} />{user.username}</label>)}</div>}
          </fieldset>
          <button type="submit" disabled={submitting || loadingUsers} className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm text-[var(--primary-foreground)] disabled:opacity-50">{submitting && <Loader2 className="h-4 w-4 animate-spin" />}创建教学班</button>
        </form>
      </div>
    </main>
  );
}
