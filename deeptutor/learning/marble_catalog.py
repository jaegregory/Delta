"""Marble 学习图谱到 DeepTutor 精通路径的数据适配器。

该模块只负责确定性的数据读取、先修关系展开和知识类型映射；不调用模型，
也不把 Marble 数据误标为中国教材或中国课标。
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Iterable

from deeptutor.learning.models import KnowledgeType


_MARBLE_TO_KNOWLEDGE_TYPE: dict[str, KnowledgeType] = {
    "CONCEPTUAL": KnowledgeType.CONCEPT,
    "LANGUAGE": KnowledgeType.CONCEPT,
    "META": KnowledgeType.DESIGN,
    "PROCEDURAL": KnowledgeType.PROCEDURE,
    "REPRESENTATIONAL": KnowledgeType.CONCEPT,
}


@dataclass(frozen=True)
class MarbleTopic:
    """运行时所需的 Marble 知识点字段，保留来源编号以便追溯。"""

    id: str
    name: str
    subject: str
    domain: str
    description: str
    age_range_start: int | None
    age_range_end: int | None
    knowledge_type: KnowledgeType


@dataclass(frozen=True)
class MarbleDependency:
    """一条“目标依赖先修点”的有向边。"""

    topic_id: str
    prerequisite_id: str
    strength: str


class MarbleCatalog:
    """加载 Marble 数据并生成先修优先、顺序稳定的学习路径。"""

    CATALOG_ID = "marble"
    CATALOG_NOTICE = (
        "Marble Skill Taxonomy 是国际小学学习参考数据，数据库采用 ODbL 1.0，"
        "文本采用 CC BY-SA 4.0；它不等同于中国课程标准或教材。"
    )

    def __init__(
        self,
        topics_by_id: dict[str, MarbleTopic],
        dependencies_by_topic: dict[str, tuple[MarbleDependency, ...]],
    ) -> None:
        self._topics_by_id = topics_by_id
        self._dependencies_by_topic = dependencies_by_topic

    @classmethod
    def load_default(cls) -> MarbleCatalog:
        """读取随包发布的图谱数据，避免依赖相邻的开发仓库路径。"""
        root_path = Path(__file__).resolve().parent.parent / "resources" / "marble_taxonomy" / "data"
        topics_data = json.loads((root_path / "topics.json").read_text(encoding="utf-8"))
        dependencies_data = json.loads((root_path / "dependencies.json").read_text(encoding="utf-8"))
        return cls.from_records(
            topics=topics_data.get("topics", []),
            dependencies=dependencies_data.get("dependencies", []),
        )

    @classmethod
    def from_records(
        cls,
        *,
        topics: Iterable[dict[str, Any]],
        dependencies: Iterable[dict[str, Any]],
    ) -> MarbleCatalog:
        """从内存记录构造目录，供测试和未来的版本化导入复用。"""
        topics_by_id: dict[str, MarbleTopic] = {}
        for raw_topic in topics:
            topic_id = str(raw_topic.get("id") or "").strip()
            if not topic_id:
                continue
            raw_type = str(raw_topic.get("type") or "CONCEPTUAL").upper()
            knowledge_type = _MARBLE_TO_KNOWLEDGE_TYPE.get(raw_type, KnowledgeType.CONCEPT)
            topics_by_id[topic_id] = MarbleTopic(
                id=topic_id,
                name=str(raw_topic.get("name") or topic_id).strip(),
                subject=str(raw_topic.get("subject") or "").strip(),
                domain=str(raw_topic.get("domain") or "").strip(),
                description=str(raw_topic.get("description") or "").strip(),
                age_range_start=cls._to_optional_int(raw_topic.get("ageRangeStart")),
                age_range_end=cls._to_optional_int(raw_topic.get("ageRangeEnd")),
                knowledge_type=knowledge_type,
            )

        dependency_lists: dict[str, list[MarbleDependency]] = defaultdict(list)
        for raw_dependency in dependencies:
            topic_id = str(raw_dependency.get("topicId") or "").strip()
            prerequisite_id = str(raw_dependency.get("prerequisiteId") or "").strip()
            if not topic_id or not prerequisite_id:
                continue
            dependency_lists[topic_id].append(
                MarbleDependency(
                    topic_id=topic_id,
                    prerequisite_id=prerequisite_id,
                    strength=str(raw_dependency.get("strength") or "hard").lower(),
                )
            )

        # 固定排序保证同一版本数据每次生成的学习路径一致，便于学生续学。
        dependencies_by_topic = {
            topic_id: tuple(sorted(items, key=lambda item: (item.prerequisite_id, item.strength)))
            for topic_id, items in dependency_lists.items()
        }
        return cls(topics_by_id, dependencies_by_topic)

    @staticmethod
    def _to_optional_int(value: Any) -> int | None:
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @classmethod
    def notice_text(cls) -> str:
        """返回 API 与界面可展示的来源和许可摘要。"""
        return cls.CATALOG_NOTICE

    def get_topic(self, topic_id: str) -> MarbleTopic:
        """按稳定 ID 获取知识点；未知 ID 必须显式报错。"""
        topic = self._topics_by_id.get(topic_id)
        if topic is None:
            raise ValueError(f"Unknown Marble topic: {topic_id}")
        return topic

    def subject_summaries(self) -> list[dict[str, int | str]]:
        """提供前端选择器需要的学科与知识点数量。"""
        counts = Counter(topic.subject for topic in self._topics_by_id.values() if topic.subject)
        return [
            {"subject": subject, "topic_count": count}
            for subject, count in sorted(counts.items(), key=lambda item: item[0])
        ]

    def search_topics(
        self,
        query: str = "",
        subject: str = "",
        limit: int = 30,
    ) -> list[MarbleTopic]:
        """按名称检索候选目标；空查询只返回指定学科的稳定前序结果。"""
        normalized_query = query.strip().lower()
        normalized_subject = subject.strip().lower()
        candidates = [
            topic
            for topic in self._topics_by_id.values()
            if (not normalized_subject or topic.subject.lower() == normalized_subject)
            and (not normalized_query or normalized_query in topic.name.lower())
        ]
        return sorted(candidates, key=lambda topic: (topic.subject, topic.domain, topic.name, topic.id))[0:limit]

    def learning_path(
        self,
        target_ids: list[str],
        include_soft: bool = False,
    ) -> list[MarbleTopic]:
        """深度优先展开并拓扑排序，确保先修点总在其目标之前。"""
        if not target_ids:
            raise ValueError("At least one Marble target topic is required")

        ordered_ids: list[str] = []
        permanent_ids: set[str] = set()
        visiting_ids: set[str] = set()

        def visit(topic_id: str) -> None:
            self.get_topic(topic_id)
            if topic_id in permanent_ids:
                return
            if topic_id in visiting_ids:
                raise ValueError(f"Marble prerequisite cycle detected at: {topic_id}")

            visiting_ids.add(topic_id)
            for dependency in self._dependencies_by_topic.get(topic_id, ()):
                if dependency.strength == "soft" and not include_soft:
                    continue
                if dependency.prerequisite_id in self._topics_by_id:
                    visit(dependency.prerequisite_id)
            visiting_ids.remove(topic_id)
            permanent_ids.add(topic_id)
            ordered_ids.append(topic_id)

        for target_id in target_ids:
            visit(target_id.strip())
        return [self._topics_by_id[topic_id] for topic_id in ordered_ids]


__all__ = ["MarbleCatalog", "MarbleDependency", "MarbleTopic"]
