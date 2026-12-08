"""LLM Wiki - Compile workflow (raw sources -> wiki pages -> lint -> PR).

Deterministic parts (clone, find pending sources, manifest, commit, PR) are plain
function steps; the creative parts (writing/updating pages, linting) are agent steps.
All steps share one workspace keyed by the workflow session id.

    prepare  (fn)    clone wiki repo, list raw/ files not yet compiled, create branch
    compile  (agent) write source summaries, update entity/concept pages, index.md, log.md
    lint     (agent) fix broken links, orphans, contradictions, index consistency
    publish  (fn)    update manifest, commit, push, open draft PR

After the PR is merged, call ``POST /admin/wiki/reindex`` (e.g. from an Azure Pipeline)
to refresh the query agent's mirror and pgvector index.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agno.run import RunContext
from agno.workflow import Step, StepInput, StepOutput, Workflow

from core.agent_factory import build_agent, coding_tools
from core.wiki import mark_compiled, pending_raw_files, wiki_repo_alias
from core.workspace import workspace_for
from db.session import get_postgres_db
from tools.azure_devops import AzureDevOpsTools

WORKFLOW_ID = "wiki-compile"


def _workspace(run_context: RunContext | None) -> Path:
    return workspace_for(WORKFLOW_ID, run_context.session_id if run_context else None)


def _wiki_tools(workspace: Path, cfg: dict[str, Any]) -> list:
    # Compiler/linter only edit files; git + PR are handled by function steps.
    return [coding_tools(workspace, write=True, shell=False)]


def prepare(step_input: StepInput, run_context: RunContext) -> StepOutput:
    ws = _workspace(run_context)
    ado = AzureDevOpsTools(ws, allowed_repos=[wiki_repo_alias()])
    status = ado.clone_repository(wiki_repo_alias())
    if status.startswith("Error"):
        return StepOutput(content=status, success=False, stop=True)

    pending = pending_raw_files(ws)
    if not pending:
        return StepOutput(content="No new raw sources to compile. Nothing to do.", stop=True)

    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    branch_status = ado.create_branch(f"agent/wiki-compile-{stamp}")
    if branch_status.startswith("Error"):
        return StepOutput(content=branch_status, success=False, stop=True)

    if run_context.session_state is not None:
        run_context.session_state["pending_raw_files"] = pending
    files = "\n".join(f"- {p}" for p in pending)
    note = step_input.input or ""
    return StepOutput(
        content=(
            f"The wiki repo is checked out at the workspace root.\n"
            f"Compile these NEW raw sources into the wiki (follow the wiki-compile skill):\n{files}\n\n"
            f"Extra guidance from the requester: {note}"
        )
    )


def publish(step_input: StepInput, run_context: RunContext) -> StepOutput:
    ws = _workspace(run_context)
    state = run_context.session_state or {}
    pending: list[str] = state.get("pending_raw_files") or pending_raw_files(ws)
    mark_compiled(ws, pending, datetime.now(UTC).strftime("%Y-%m-%d"))

    ado = AzureDevOpsTools(ws, allowed_repos=[wiki_repo_alias()])
    push = ado.commit_and_push(f"wiki: compile {len(pending)} source(s)")
    if push.startswith("Error"):
        return StepOutput(content=push, success=False)

    lint_report = step_input.get_step_content("lint") or ""
    description = (
        "Automated wiki compilation by the `wiki-compile` workflow.\n\n"
        "### Sources compiled\n" + "\n".join(f"- `{p}`" for p in pending) + "\n\n"
        "### Lint report\n" + str(lint_report)[:3000]
    )
    pr = ado.create_pull_request(f"wiki: compile {len(pending)} new source(s)", description)
    return StepOutput(content=f"{push}\nPull request: {pr}", success=not pr.startswith("Error"))


def get_workflow() -> Workflow:
    compiler = build_agent(
        "wiki-compiler",
        agent_id="wiki-compiler",
        display_name="Wiki Compiler",
        tools_builder=_wiki_tools,
        workspace_owner=WORKFLOW_ID,
    )
    linter = build_agent(
        "wiki-linter",
        agent_id="wiki-linter",
        display_name="Wiki Linter",
        tools_builder=_wiki_tools,
        workspace_owner=WORKFLOW_ID,
    )
    return Workflow(
        id=WORKFLOW_ID,
        name="Wiki Compile",
        description="Compile new raw sources in the wiki repo into wiki pages, lint, and open a PR.",
        db=get_postgres_db(),
        steps=[
            Step(name="prepare", executor=prepare),
            Step(name="compile", agent=compiler),
            Step(name="lint", agent=linter),
            Step(name="publish", executor=publish),
        ],
    )
