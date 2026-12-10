from dataclasses import asdict

from .experiments import assignment, identity, number


def evaluate(query, records, policy, context):
    lane = query.get("lane", "podcast")
    if lane not in ("podcast", "short-form"):
        raise ValueError("未知录制入口")
    now = number(query.get("minute"), "最早分钟", 0, 1440)
    speakers = number(query.get("speakers"), "录制人数", 1, 15)
    max_fee = number(query.get("max_fee", 50000), "费用上限", 1, 50000)
    actor = identity(context.get("actor", "demo-viewer"))
    group = assignment(actor, lane, records, policy)
    options = []
    for row in records:
        if row.get("type") != "room" or row.get("lane") != lane or row.get("bookable") is not True:
            continue
        try:
            cost = number(row["fee"], "棚位费用", 1, 50000)
            begin = number(row["start"], "起录分钟", 0, 1440)
            capacity = number(row["capacity"], "麦位", 1, 15)
        except (KeyError, ValueError):
            continue
        if begin < now or cost > max_fee or capacity < speakers:
            continue
        quote = {"id": row["id"], "start": begin, "fee": cost, "capacity": capacity, "schedule": row["schedule"]}
        rank = (begin, cost, row["id"]) if group.arm == "fast" else (cost, begin, row["id"])
        options.append((rank, quote))
    return {"items": [record for _, record in sorted(options)[:8]], "assignment": asdict(group)}
