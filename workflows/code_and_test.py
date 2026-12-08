"""Code -> Test workflow.

    implement (Coding Agent) clone repo, branch, change, run checks, push, open draft PR
    test      (Test Agent)   run the full test suite in the same workspace, comment on the PR

Input example: "repo: backend\ntask: Add a /healthz endpoint returning build version".
Both agents share one workspace (keyed by the workflow session id).
"""

from __future__ import annotations

from agno.workflow import Step, Workflow

from agents import coding, tester
from db.session import get_postgres_db

WORKFLOW_ID = "code-and-test"


def get_workflow() -> Workflow:
    return Workflow(
        id=WORKFLOW_ID,
        name="Code and Test",
        description="Coding Agent implements a change and opens a PR; Test Agent verifies it and comments.",
        db=get_postgres_db(),
        steps=[
            Step(name="implement", agent=coding.get_agent(workspace_owner=WORKFLOW_ID)),
            Step(name="test", agent=tester.get_agent(workspace_owner=WORKFLOW_ID)),
        ],
    )
