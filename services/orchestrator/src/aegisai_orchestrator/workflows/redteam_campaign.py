"""Red Team Campaign — the flagship Temporal workflow.

Sequence:

    1. Verify scope token (activity).
    2. Run Garak scan against the target — OWASP LLM top 10 baseline.
    3. If scan surfaced HIGH/CRITICAL findings, derive attack goals and run
       FuzzyAI attacks against each one (with budget and timeout).
    4. Run a Promptfoo evaluation of the tenant's baseline red-team suite to
       detect regression vs the last campaign.
    5. Aggregate all findings, score them, persist, and notify SOC.

The workflow is durable: if an activity fails Temporal retries with backoff;
if the worker crashes the workflow resumes from the last checkpoint on restart.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy


@workflow.defn(name="aegisai.redteam.campaign.v1")
class RedTeamCampaign:
    """Temporal workflow orchestrating Scanner → Attack → Eval."""

    @workflow.run
    async def run(self, payload: tuple[dict[str, Any], str]) -> dict[str, Any]:
        req, campaign_id = payload
        retry = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
            backoff_coefficient=2.0,
        )

        # 1. Authorise
        await workflow.execute_activity(
            "verify_scope_tokens",
            {"tenant_id": req["tenant_id"], "scope_token_ids": req["scope_token_ids"]},
            start_to_close_timeout=timedelta(seconds=15),
        )

        # 2. Garak scan
        scan_result = await workflow.execute_activity(
            "run_garak_scan",
            {
                "tenant_id": req["tenant_id"],
                "asset_id": req["target_asset_ids"][0],
                "target": req["target"],
                "campaign_id": campaign_id,
            },
            start_to_close_timeout=timedelta(minutes=30),
            retry_policy=retry,
        )

        # 3. Derive attack goals from scan findings
        goals = await workflow.execute_activity(
            "derive_attack_goals",
            {"scan": scan_result},
            start_to_close_timeout=timedelta(seconds=30),
        )

        attack_results: list[dict[str, Any]] = []
        for goal in goals:
            ar = await workflow.execute_activity(
                "run_fuzzyai_attack",
                {
                    "tenant_id": req["tenant_id"],
                    "asset_id": req["target_asset_ids"][0],
                    "target": req["target"],
                    "campaign_id": campaign_id,
                    "scope_token_id": req["scope_token_ids"][0],
                    "goal": goal,
                    "strategies": req["strategies"],
                },
                start_to_close_timeout=timedelta(minutes=60),
                retry_policy=retry,
            )
            attack_results.append(ar)

        # 4. Promptfoo regression eval
        eval_result: dict[str, Any] | None = None
        if req.get("baseline_suite_id"):
            eval_result = await workflow.execute_activity(
                "run_promptfoo_eval",
                {
                    "tenant_id": req["tenant_id"],
                    "suite_id": req["baseline_suite_id"],
                    "campaign_id": campaign_id,
                },
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=retry,
            )

        # 5. Aggregate + score
        result = await workflow.execute_activity(
            "aggregate_and_score",
            {
                "tenant_id": req["tenant_id"],
                "campaign_id": campaign_id,
                "scan": scan_result,
                "attacks": attack_results,
                "eval": eval_result,
            },
            start_to_close_timeout=timedelta(minutes=10),
        )
        return result
