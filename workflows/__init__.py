"""Workflow registry. Add new workflows to WORKFLOW_FACTORIES."""

from __future__ import annotations

from collections.abc import Callable

from agno.workflow import Workflow

from workflows import code_and_test, wiki_compile

# <new-workflow-import>

WORKFLOW_FACTORIES: list[Callable[[], Workflow]] = [
    wiki_compile.get_workflow,
    code_and_test.get_workflow,
    # <new-workflow-factory>
]


def get_workflows() -> list[Workflow]:
    return [factory() for factory in WORKFLOW_FACTORIES]
