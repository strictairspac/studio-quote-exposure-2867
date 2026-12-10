from hashlib import sha256

from .engine import evaluate
from .experiments import number


def apply(command, payload, records, policy, context):
    index = {row["id"]: row for row in records}
    if command == "record_quote":
        query = payload.get("quote_query")
        identifier = payload.get("quote_ref")
        if not isinstance(query, dict) or not isinstance(identifier, str) or not identifier.startswith("SQ-"):
            raise ValueError("缺少可重新核对的报价请求")
        if identifier in index:
            raise ValueError("报价编号已用于归因")
        results = evaluate(query, records, policy, context)
        group = results["assignment"]
        if group["trial"] is None or group["reason"] == "guardrail_stop" or not results["items"]:
            raise ValueError("该报价未曝光于活动试验")
        winner = results["items"][0]["id"]
        if payload.get("offered") != winner:
            raise ValueError("报价棚位和实际曝光不一致")
        status = payload.get("status")
        if status not in ("quoted", "conflict"):
            raise ValueError("未知报价结果")
        snapshot = {"id": identifier, "type": "receipt", "experiment": group["trial"], "epoch": group["epoch"],
                    "arm": group["arm"], "outcome": status, "room": winner,
                    "booking_fingerprint": sha256(f"{context.get('actor')}:{identifier}".encode()).hexdigest()}
        related = [row for row in records if row.get("type") == "receipt" and row.get("experiment") == group["trial"]
                   and row.get("epoch") == group["epoch"] and row.get("arm") == "fast"]
        if group["arm"] == "fast":
            related.append(snapshot)
        conflicts = sum(row["outcome"] == "conflict" for row in related)
        stopped = len(related) >= policy["min_samples"] and conflicts * 10000 >= len(related) * policy["stop_bp"]
        trial = index[group["trial"]]
        changes = [snapshot, {**trial, "stopped": True, "cause": "booking_conflicts"}] if stopped else [snapshot]
        return {"changes": changes, "response": {"receipt": identifier, "stopped": stopped, "observations": len(related)}}
    if command == "halt_trial":
        trial = index.get(payload.get("trial"))
        if not trial or trial.get("type") != "trial" or trial.get("stopped"):
            raise ValueError("该试验无法停止")
        epoch = number(payload.get("epoch"), "试验世代", 1, 999999)
        proof = payload.get("case")
        if epoch != trial["epoch"] or not isinstance(proof, str) or not proof.startswith("OPS-"):
            raise ValueError("须核对当前试验和故障回执")
        return {"changes": [{**trial, "stopped": True, "cause": proof}], "response": {"trial": trial["id"], "stopped": True}}
    raise ValueError("未知棚位实验操作")
