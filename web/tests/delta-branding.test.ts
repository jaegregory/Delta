import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import test from "node:test";

function readWebSource(relativePath: string): string {
  return readFileSync(resolve(process.cwd(), relativePath), "utf8");
}

test("visible product surfaces use the Delta 智学伴 brand", () => {
  const layoutSource = readWebSource("app/layout.tsx");
  const loginSource = readWebSource("app/(auth)/login/page.tsx");
  const registerSource = readWebSource("app/(auth)/register/page.tsx");
  const adminSource = readWebSource("app/(admin)/admin/users/page.tsx");

  assert.match(layoutSource, /title: "Delta 智学伴 AI 家教"/);
  assert.match(loginSource, />\s*Delta\s*</);
  assert.match(registerSource, />\s*Delta\s*</);
  assert.match(adminSource, /学习者管理/);
  assert.doesNotMatch(loginSource, />\s*DeepTutor\s*</);
  assert.doesNotMatch(registerSource, />\s*DeepTutor\s*</);
  assert.doesNotMatch(adminSource, /DeepTutor Admin/);
});

test("student navigation puts today learning first and hides workspace tools", () => {
  const sidebarSource = readWebSource("components/sidebar/SidebarShell.tsx");

  assert.match(
    sidebarSource,
    /href: "\/space\/learning",\s*label: "今日学习"/s,
  );
  assert.doesNotMatch(sidebarSource, /label: "Partners"/);
  assert.doesNotMatch(sidebarSource, /label: "My Agents"/);
  assert.doesNotMatch(sidebarSource, /label: "Co-Writer"/);
  assert.doesNotMatch(sidebarSource, /label: "Book"/);
});
