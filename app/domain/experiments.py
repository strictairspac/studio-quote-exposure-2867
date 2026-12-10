from dataclasses import dataclass
from hashlib import sha256


def number(value, label, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{label}超出范围")
    return value


def identity(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 90:
        raise ValueError("节目账号无效")
    return value


def bucket(value, salt):
    return int.from_bytes(sha256(f"{salt}:{value}".encode()).digest()[:8], "big") % 10000


@dataclass(frozen=True)
class Assignment:
    trial: str | None
    arm: str
    reason: str
    epoch: int


def assignment(actor, lane, records, policy):
    for trial in policy["trials"]:
        if lane not in trial["lanes"] or bucket(actor, trial["salt"]) >= trial["share_bp"]:
            continue
        states = [row for row in records if row.get("type") == "trial" and row["id"] == trial["id"]]
        if not states or states[0]["stopped"]:
            return Assignment(trial["id"], "base", "guardrail_stop", trial["epoch"])
        arm = "fast" if bucket(actor, trial["salt"] + ":arm") < trial["treatment_bp"] else "base"
        return Assignment(trial["id"], arm, "traffic_allocated", trial["epoch"])
    return Assignment(None, "base", "outside_cohort", 0)
