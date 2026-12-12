"""Shared helpers for the collectors."""

from __future__ import annotations

from scanner.textutil import clean_text


def posted(value: object) -> str:
    return clean_text(value)[:40]


def run_actor(actor_id: str, run_input: dict, token: str, timeout_secs: int = 1200) -> list[dict]:
    from apify_client import ApifyClient

    client = ApifyClient(token)
    run = client.actor(actor_id).call(run_input=run_input, timeout_secs=timeout_secs)
    status = (run or {}).get("status")
    if status not in (None, "SUCCEEDED"):
        raise RuntimeError(f"{actor_id} 结束状态是 {status}")
    dataset_id = run["defaultDatasetId"]
    return list(client.dataset(dataset_id).iterate_items())


def require_token(token: str) -> str:
    if not token:
        raise RuntimeError("缺少 APIFY_TOKEN")
    return token
