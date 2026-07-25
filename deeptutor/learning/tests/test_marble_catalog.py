"""Marble 学习图谱适配器的行为测试。"""

from __future__ import annotations

import pytest

from deeptutor.learning.marble_catalog import MarbleCatalog


def _makeCatalog() -> MarbleCatalog:
    """构造一个小型图谱，避免测试依赖完整的第三方数据集。"""
    return MarbleCatalog.from_records(
        topics=[
            {
                "id": "foundation",
                "name": "数感基础",
                "type": "CONCEPTUAL",
                "subject": "Mathematics",
                "domain": "Number",
            },
            {
                "id": "optional",
                "name": "估算",
                "type": "REPRESENTATIONAL",
                "subject": "Mathematics",
                "domain": "Number",
            },
            {
                "id": "target",
                "name": "两位数加法",
                "type": "PROCEDURAL",
                "subject": "Mathematics",
                "domain": "Number",
            },
        ],
        dependencies=[
            {
                "topicId": "target",
                "prerequisiteId": "foundation",
                "strength": "hard",
                "reason": "先理解数的组成。",
            },
            {
                "topicId": "target",
                "prerequisiteId": "optional",
                "strength": "soft",
                "reason": "估算有助于检查结果。",
            },
        ],
    )


def testLearningPathOrdersHardPrerequisitesBeforeRequestedTopic() -> None:
    """路径必须先给出硬性先修点，之后才给出学生选择的目标。"""
    catalog = _makeCatalog()

    path = catalog.learning_path(["target"])

    assert [topic.id for topic in path] == ["foundation", "target"]


def testLearningPathIncludesSoftPrerequisitesOnlyWhenRequested() -> None:
    """软先修点默认不增加学习负担，显式选择后才进入路径。"""
    catalog = _makeCatalog()

    path = catalog.learning_path(["target"], include_soft=True)

    assert [topic.id for topic in path] == ["foundation", "optional", "target"]


def testLearningPathRejectsUnknownTopicId() -> None:
    """未知知识点不能静默创建空学习路径。"""
    catalog = _makeCatalog()

    with pytest.raises(ValueError, match="Unknown Marble topic"):
        catalog.learning_path(["does-not-exist"])


def testLearningPathMapsMarbleTypesToDeepTutorTypes() -> None:
    """过程型知识点应沿用 DeepTutor 的程序型掌握策略。"""
    catalog = _makeCatalog()

    topic = catalog.get_topic("target")

    assert topic.knowledge_type.value == "procedure"
