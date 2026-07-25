import assert from "node:assert/strict";
import test from "node:test";

import {
  fetchAdminLearningOverview,
  fetchLearningReport,
  fetchMarbleSubjects,
  importFromMarble,
  updateLearningContext,
} from "../lib/learning-api";

test("fetchAdminLearningOverview requests the admin-only monitoring snapshot", async () => {
  const originalFetch = globalThis.fetch;
  let requestUrl = "";
  globalThis.fetch = async (input) => {
    requestUrl = String(input);
    return new Response(
      JSON.stringify({ totals: { students: 0 }, students: [] }),
      { status: 200 },
    );
  };

  try {
    assert.deepEqual(await fetchAdminLearningOverview(), {
      totals: { students: 0 },
      students: [],
    });
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(requestUrl, "/api/v1/learning/admin/overview");
});

test("importFromMarble sends the selected target and prerequisite preference", async () => {
  const originalFetch = globalThis.fetch;
  let requestUrl = "";
  let requestInit: RequestInit | undefined;

  globalThis.fetch = async (input, init) => {
    requestUrl = String(input);
    requestInit = init;
    return new Response(JSON.stringify({ status: "ok" }), { status: 200 });
  };

  try {
    await importFromMarble("primary_math", ["mt_target"], true);
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(
    requestUrl,
    "/api/v1/learning/progress/primary_math/import-from-marble",
  );
  assert.equal(requestInit?.method, "POST");
  assert.deepEqual(JSON.parse(String(requestInit?.body)), {
    target_topic_ids: ["mt_target"],
    include_soft: true,
  });
});

test("fetchMarbleSubjects unwraps the API catalog envelope", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () =>
    new Response(
      JSON.stringify({
        catalog: "marble",
        subjects: [{ subject: "Mathematics", topic_count: 12 }],
      }),
      { status: 200 },
    );

  try {
    assert.deepEqual(await fetchMarbleSubjects(), [
      { subject: "Mathematics", topic_count: 12 },
    ]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("importFromMarble sends the optional K12 learning context", async () => {
  const originalFetch = globalThis.fetch;
  let requestInit: RequestInit | undefined;
  globalThis.fetch = async (_input, init) => {
    requestInit = init;
    return new Response(JSON.stringify({ status: "ok" }), { status: 200 });
  };

  try {
    await importFromMarble("math_path", ["mt_target"], false, {
      education_stage: "primary",
      grade: "grade_5",
    });
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.deepEqual(JSON.parse(String(requestInit?.body)), {
    target_topic_ids: ["mt_target"],
    include_soft: false,
    education_stage: "primary",
    grade: "grade_5",
  });
});

test("learning report helpers use the path context and report endpoints", async () => {
  const originalFetch = globalThis.fetch;
  const requests: Array<{ url: string; init?: RequestInit }> = [];
  globalThis.fetch = async (input, init) => {
    requests.push({ url: String(input), init });
    return new Response(JSON.stringify({ status: "ok", summary: {} }), { status: 200 });
  };

  try {
    await updateLearningContext("physics_path", {
      education_stage: "junior",
      grade: "grade_8",
      subject: "Physics",
      learning_goal: "掌握力学基础",
    });
    await fetchLearningReport("physics_path");
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(requests[0]?.url, "/api/v1/learning/progress/physics_path/context");
  assert.equal(requests[0]?.init?.method, "PUT");
  assert.deepEqual(JSON.parse(String(requests[0]?.init?.body)), {
    education_stage: "junior",
    grade: "grade_8",
    subject: "Physics",
    learning_goal: "掌握力学基础",
  });
  assert.equal(requests[1]?.url, "/api/v1/learning/progress/physics_path/report");
});
