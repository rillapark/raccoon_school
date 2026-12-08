"""Graph state (docs/SPEC.md §7).

The run graph fans out one `PostingState` subgraph per posting so postings are
processed in parallel. Fields keep the SPEC's names; per-posting fields
(current_author, drafts, review, retry_count) live in the subgraph, and the
run-level `approved` / `cost_usd` are merged back with reducers.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

PostingStatus = Literal[
    "drafting", "aborted", "human_approved", "human_edited", "rejected_by_human", "saved"
]


class AcademyState(TypedDict, total=False):
    run_id: str
    request: str                                    # masked request text
    profile: dict[str, Any]                         # masked profile
    postings: list[str]
    approved: Annotated[list[dict[str, Any]], operator.add]
    failures: Annotated[list[dict[str, Any]], operator.add]
    cost_usd: Annotated[float, operator.add]


class PostingOutput(TypedDict, total=False):
    """What one posting branch hands back to the run graph."""

    approved: Annotated[list[dict[str, Any]], operator.add]
    failures: Annotated[list[dict[str, Any]], operator.add]
    cost_usd: Annotated[float, operator.add]


class PostingState(PostingOutput, total=False):
    run_id: str
    request: str
    profile: dict[str, Any]
    posting: str
    posting_index: int
    current_author: str                 # agent_id whose draft is under review
    drafts: dict[str, dict[str, Any]]   # agent_id -> latest draft (JSON)
    review: dict[str, Any] | None       # latest Review
    retry_count: int                    # rewrites done after a rejection
    status: PostingStatus
