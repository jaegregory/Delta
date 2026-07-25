"""Guided Learning API Router."""

from __future__ import annotations

import html
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pydantic import ValidationError as PydanticValidationError

from deeptutor.learning import policy as learning_policy
from deeptutor.learning import prompts as learning_prompts
from deeptutor.learning.models import (
    KnowledgePoint,
    KnowledgeType,
    LearningContext,
    LearningModule,
    LearningStage,
)
from deeptutor.learning.marble_catalog import MarbleCatalog
from deeptutor.learning.service import LearningService
from deeptutor.learning.storage import LearningStore
from deeptutor.api.routers.auth import require_admin
from deeptutor.multi_user.paths import get_path_service_for_scope, scope_for_user
from deeptutor.services.auth import list_users
from deeptutor.services.settings.interface_settings import get_ui_language
from deeptutor.utils.json_parser import parse_json_response

router = APIRouter()


def get_learning_service() -> LearningService:
    # Create a fresh store + service per request to avoid object-level race conditions.
    store = LearningStore()
    return LearningService(store)


def _validate_book_id(book_id: str) -> None:
    """Reject empty or path-traversal-bearing book ids (shared by all endpoints)."""
    if not book_id or ".." in book_id or "/" in book_id or "\\" in book_id or ":" in book_id:
        raise HTTPException(status_code=400, detail="Invalid book_id")


def _parse_modules(body_modules: list[dict]) -> list[LearningModule]:
    """Parse raw module dicts into LearningModule objects (shared by init/replace)."""
    modules: list[LearningModule] = []
    for i, m in enumerate(body_modules):
        kps_data = m.get("knowledge_points", [])
        try:
            kps = [KnowledgePoint(**kp) for kp in kps_data]
        except PydanticValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid knowledge_point data in modules[{i}]: {exc.errors()}",
            ) from exc
        # Remove knowledge_points from m to avoid duplicate argument to LearningModule.
        m_clean = {k: v for k, v in m.items() if k != "knowledge_points"}
        try:
            modules.append(LearningModule(knowledge_points=kps, **m_clean))
        except PydanticValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid module data in modules[{i}]: {exc.errors()}",
            ) from exc
    return modules


def _validate_runnable_modules(modules: list[LearningModule], *, status_code: int = 400) -> None:
    if not modules:
        raise HTTPException(
            status_code=status_code, detail="At least one learning module is required"
        )
    for mod in modules:
        if not mod.knowledge_points:
            raise HTTPException(
                status_code=status_code,
                detail=f"Module {mod.id!r} must contain at least one knowledge point",
            )


async def _cancel_active_learning_turn(book_id: str) -> None:
    from deeptutor.services.session import get_turn_runtime_manager

    runtime = get_turn_runtime_manager()
    active_turn = await runtime.store.get_active_turn(book_id)
    if active_turn:
        await runtime.cancel_turn(active_turn["id"])


# ── Request models ───────────────────────────────────────────────────────────


class InitModulesRequest(BaseModel):
    modules: list[dict]  # list of LearningModule-compatible dicts


class ChapterImport(BaseModel):
    title: str
    knowledge_points: list[str] = []


class ImportFromBookRequest(BaseModel):
    chapters: list[ChapterImport]


class ImportFromMarbleRequest(BaseModel):
    """前端选择 Marble 目标知识点后提交的最小导入请求。"""

    target_topic_ids: list[str]
    include_soft: bool = False
    max_topics: int = Field(default=40, ge=1, le=100)
    education_stage: str = Field(default="", max_length=50)
    grade: str = Field(default="", max_length=50)


class LearningContextRequest(BaseModel):
    """学生或家长为一条路径补充的学习语境。"""

    education_stage: str = Field(default="", max_length=50)
    grade: str = Field(default="", max_length=50)
    subject: str = Field(default="", max_length=100)
    learning_goal: str = Field(default="", max_length=200)


# ── Endpoints ────────────────────────────────────────────────────────────────


@router.get("/progress")
async def list_all_progress():
    service = get_learning_service()
    return service.list_progress()


@router.get("/progress/{book_id}")
async def get_progress(book_id: str):
    _validate_book_id(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    return progress.model_dump()


@router.get("/progress/{book_id}/map")
async def get_progress_map(book_id: str):
    """The dashboard view of a path: the gate-decided next step plus a map of
    every objective's status (new / learning / mastered). The per-type gate
    lives in ``learning.policy`` so the dashboard and the tutor agree."""
    _validate_book_id(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    return {
        "book_id": book_id,
        "next": learning_policy.next_objective(progress).to_dict(),
        "map": learning_policy.map_summary(progress),
    }


@router.put("/progress/{book_id}/context")
async def update_learning_context(book_id: str, body: LearningContextRequest):
    """保存一条路径的学段、年级、学科和可追踪学习目标。"""
    _validate_book_id(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    progress.learning_context = LearningContext(
        education_stage=body.education_stage.strip(),
        grade=body.grade.strip(),
        subject=body.subject.strip(),
        learning_goal=body.learning_goal.strip(),
        source="manual",
    )
    service.save(progress)
    return {"status": "ok", "context": progress.learning_context.model_dump()}


@router.get("/progress/{book_id}/report")
async def get_learning_report(book_id: str):
    """聚合精通路径证据，生成学生和家长都可阅读的学情快照。"""
    _validate_book_id(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    mastery_map = learning_policy.map_summary(progress)
    needs_attention = [
        {
            "id": knowledge_point["id"],
            "name": knowledge_point["name"],
            "type": knowledge_point["type"],
            "status": knowledge_point["status"],
            "mastery": knowledge_point["mastery"],
        }
        for module in mastery_map["modules"]
        for knowledge_point in module["knowledge_points"]
        if knowledge_point["status"] == "learning"
    ]
    needs_attention.sort(key=lambda item: (item["mastery"], item["name"]))
    counts = mastery_map["counts"]
    return {
        "book_id": book_id,
        "context": progress.learning_context.model_dump(),
        "summary": {
            "total_objectives": counts["total"],
            "mastered_objectives": counts["mastered"],
            "learning_objectives": counts["learning"],
            "new_objectives": counts["new"],
            "due_reviews": mastery_map["due_reviews"],
            "active_error_records": sum(
                record.status in {"active", "retrying"} for record in progress.error_records
            ),
            "complete": mastery_map["complete"],
        },
        "next": learning_policy.next_objective(progress).to_dict(),
        "needs_attention": needs_attention[:5],
    }


@router.get("/admin/overview")
async def get_admin_learning_overview(_: object = Depends(require_admin)) -> dict:
    """返回管理员监管所需的匿名学习汇总，不暴露路径内容或学生作答。"""
    totals = {
        "students": 0,
        "active_paths": 0,
        "objectives": 0,
        "mastered_objectives": 0,
        "due_reviews": 0,
        "active_error_records": 0,
    }

    for user in list_users():
        # 只统计仍可登录的普通账号；管理员和停用用户不属于学习监管范围。
        if user.get("role") != "user" or user.get("disabled", False):
            continue
        userId = str(user.get("id") or "").strip()
        if not userId:
            continue

        totals["students"] += 1
        userScope = scope_for_user(userId, is_admin=False)
        pathService = get_path_service_for_scope(userScope)
        store = LearningStore(root=pathService.get_workspace_dir() / "learning")

        for bookId in store.list_all():
            progress = store.load(bookId)
            if progress is None:
                continue
            masteryMap = learning_policy.map_summary(progress)
            counts = masteryMap["counts"]
            # 空壳进度记录不算一条已开始的学习路径。
            if counts["total"] == 0:
                continue
            totals["active_paths"] += 1
            totals["objectives"] += counts["total"]
            totals["mastered_objectives"] += counts["mastered"]
            totals["due_reviews"] += masteryMap["due_reviews"]
            totals["active_error_records"] += sum(
                record.status in {"active", "retrying"} for record in progress.error_records
            )

    return {"totals": totals, "students": []}


@router.post("/progress/{book_id}/init-modules")
async def init_modules(book_id: str, body: InitModulesRequest):
    _validate_book_id(book_id)
    modules = _parse_modules(body.modules)
    _validate_runnable_modules(modules)
    await _cancel_active_learning_turn(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    service.init_modules(progress, modules)
    progress.current_module_id = modules[0].id
    progress.current_kp_index = 0
    service.save(progress)
    return {"status": "ok", "module_count": len(modules)}


@router.post("/progress/{book_id}/import-from-book")
async def import_from_book(book_id: str, body: ImportFromBookRequest):
    _validate_book_id(book_id)
    modules = []
    for i, ch in enumerate(body.chapters):
        kps = [
            KnowledgePoint(
                id=f"{book_id}_ch{i}_kp{j}",
                name=kp_name,
                type=KnowledgeType("concept"),
                module_id=f"{book_id}_ch{i}",
            )
            for j, kp_name in enumerate(ch.knowledge_points)
        ]
        modules.append(
            LearningModule(
                id=f"{book_id}_ch{i}",
                name=ch.title or f"Chapter {i + 1}",
                order=i,
                pass_threshold=0.7,
                knowledge_points=kps,
            )
        )
    _validate_runnable_modules(modules)
    await _cancel_active_learning_turn(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    service.init_modules(progress, modules)
    progress.current_module_id = modules[0].id
    progress.current_kp_index = 0
    service.save(progress)
    return {"status": "ok", "module_count": len(modules)}


# ── Marble Skill Taxonomy catalog ------------------------------------------


def _get_marble_catalog() -> MarbleCatalog:
    """集中读取随应用打包的图谱，避免 API 请求依赖外部仓库路径。"""
    return MarbleCatalog.load_default()


@router.get("/catalogs/marble/subjects")
async def list_marble_subjects():
    """返回可用于前端筛选的 Marble 学科及各自的知识点数量。"""
    catalog = _get_marble_catalog()
    return {
        "catalog": MarbleCatalog.CATALOG_ID,
        "catalog_notice": MarbleCatalog.notice_text(),
        "subjects": catalog.subject_summaries(),
    }


@router.get("/catalogs/marble/topics")
async def search_marble_topics(query: str = "", subject: str = "", limit: int = 30):
    """按名称和学科检索可作为学习路径终点的知识点。"""
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    topics = _get_marble_catalog().search_topics(query=query, subject=subject, limit=limit)
    return {
        "catalog": MarbleCatalog.CATALOG_ID,
        "catalog_notice": MarbleCatalog.notice_text(),
        "topics": [
            {
                "id": topic.id,
                "name": topic.name,
                "subject": topic.subject,
                "domain": topic.domain,
                "age_range_start": topic.age_range_start,
                "age_range_end": topic.age_range_end,
                "type": topic.knowledge_type.value,
            }
            for topic in topics
        ],
    }


@router.post("/progress/{book_id}/import-from-marble")
async def import_from_marble(book_id: str, body: ImportFromMarbleRequest):
    """把选定目标及其先修链转换成既有的 DeepTutor 精通路径。"""
    _validate_book_id(book_id)
    catalog = _get_marble_catalog()
    try:
        path_topics = catalog.learning_path(
            body.target_topic_ids,
            include_soft=body.include_soft,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if len(path_topics) > body.max_topics:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Marble learning path has {len(path_topics)} topics, exceeding "
                f"max_topics={body.max_topics}"
            ),
        )

    module_id = f"{book_id}_marble_path"
    target_name = path_topics[-1].name
    module = LearningModule(
        id=module_id,
        name=f"Marble 学习路径：{target_name}",
        order=0,
        pass_threshold=0.7,
        knowledge_points=[
            KnowledgePoint(
                id=topic.id,
                name=topic.name,
                type=topic.knowledge_type,
                module_id=module_id,
            )
            for topic in path_topics
        ],
    )

    await _cancel_active_learning_turn(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    service.init_modules(progress, [module])
    progress.learning_context = LearningContext(
        education_stage=body.education_stage.strip(),
        grade=body.grade.strip(),
        subject=path_topics[-1].subject,
        learning_goal=target_name,
        source="marble_international_reference",
    )
    progress.current_module_id = module.id
    progress.current_kp_index = 0
    service.save(progress)
    return {
        "status": "ok",
        "catalog": MarbleCatalog.CATALOG_ID,
        "catalog_notice": MarbleCatalog.notice_text(),
        "module_count": 1,
        "knowledge_point_count": len(path_topics),
    }


@router.delete("/progress/{book_id}")
async def delete_progress(book_id: str):
    _validate_book_id(book_id)
    store = LearningStore()
    if not store.exists(book_id):
        raise HTTPException(status_code=404, detail="Progress not found")
    store.delete(book_id)
    return {"status": "ok"}


@router.post("/progress/{book_id}/redo")
async def redo_progress(book_id: str):
    _validate_book_id(book_id)
    store = LearningStore()
    progress = store.load(book_id)
    if progress is None:
        raise HTTPException(status_code=404, detail="Progress not found")
    progress.current_stage = LearningStage.DIAGNOSTIC
    progress.mastery_levels = {}
    progress.qualitative_mastery = {}
    progress.quiz_attempts = []
    progress.error_records = []
    progress.repetition_states = {}
    progress.review_queue = []
    progress.pending_question = None
    progress.feynman_retries = {}
    progress.feynman_explanations = {}
    progress.stage_failure_counts = {}
    progress.stage_failure_notes = {}
    progress.diagnostic = None
    progress.current_kp_index = 0
    progress.current_module_id = progress.modules[0].id if progress.modules else ""
    store.save(progress)
    return {"status": "ok"}


class NotebookRecordInput(BaseModel):
    id: str
    type: str = "note"
    title: str = ""
    output: str = ""


class GenerateFromNotebookRequest(BaseModel):
    notebook_id: str
    records: list[NotebookRecordInput]


@router.post("/progress/{book_id}/generate-from-notebook")
async def generate_from_notebook(book_id: str, body: GenerateFromNotebookRequest):
    _validate_book_id(book_id)
    if not body.records:
        raise HTTPException(status_code=400, detail="No records provided")

    records_data = [
        {
            "type": html.escape(r.type[:50], quote=False),
            "title": html.escape(r.title[:200], quote=False),
            "output": html.escape(r.output[:500], quote=False),
        }
        for r in body.records[:20]
    ]
    records_json = json.dumps(records_data, ensure_ascii=False)
    from deeptutor.services.llm import complete

    language = get_ui_language()
    system_prompt, prompt = learning_prompts.notebook_generation_prompts(language, records_json)
    response = await complete(prompt=prompt, system_prompt=system_prompt)
    # LLMs commonly fence/slightly-malform JSON; use the shared fence-stripping
    # repair parser instead of bare json.loads so the common case isn't a 502.
    data = parse_json_response(response, fallback=None)
    if not isinstance(data, dict):
        raise HTTPException(status_code=502, detail="LLM returned invalid JSON")

    modules_raw = data.get("modules", [])
    if not isinstance(modules_raw, list):
        raise HTTPException(
            status_code=502, detail="LLM returned invalid structure: modules is not a list"
        )
    _ALLOWED_KP_TYPES = {"memory", "concept", "procedure", "design"}
    modules = []
    for i, m in enumerate(modules_raw):
        if not isinstance(m, dict) or "name" not in m:
            continue
        fallback_name = learning_prompts.default_module_name(language, i + 1)
        module_name = str(m.get("name") or fallback_name).strip()[:200] or fallback_name
        kps = []
        for j, kp in enumerate(m.get("knowledge_points", [])):
            if not isinstance(kp, dict) or "name" not in kp:
                continue
            kp_name = str(kp["name"]).strip()[:200]
            if len(kp_name) < 2:
                continue
            kp_type = str(kp.get("type", "concept")).strip()
            if kp_type not in _ALLOWED_KP_TYPES:
                kp_type = "concept"
            kps.append(
                KnowledgePoint(
                    id=f"{book_id}_nb{i}_kp{j}",
                    name=kp_name,
                    type=KnowledgeType(kp_type),
                    module_id=f"{book_id}_nb{i}",
                )
            )
        modules.append(
            LearningModule(
                id=f"{book_id}_nb{i}",
                name=module_name,
                order=i,
                pass_threshold=0.7,
                knowledge_points=kps,
            )
        )
    _validate_runnable_modules(modules, status_code=502)
    await _cancel_active_learning_turn(book_id)
    service = get_learning_service()
    progress = service.get_or_create(book_id)
    service.init_modules(progress, modules)
    progress.current_module_id = modules[0].id
    progress.current_kp_index = 0
    service.save(progress)
    return {
        "status": "ok",
        "module_count": len(modules),
        "modules": [m.model_dump() for m in modules],
    }
