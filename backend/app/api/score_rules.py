import json
import math
import operator
from datetime import date
from fastapi import HTTPException

NUMBERS = set("play_count interact_rate jump_3s progress convert_rate traffic_ratio total_score".split())
FIELDS = NUMBERS | set("title up_name director publish_date is_checked difficulty efficiency tags ranking_status".split())
EMPTY = {"is_empty", "is_not_empty"}
COMPARE = {"eq": operator.eq, "neq": operator.ne, "gt": operator.gt, "gte": operator.ge,
           "lt": operator.lt, "lte": operator.le, "before": operator.lt, "after": operator.gt}


def normalize(key, value):
    if value is None or not str(value).strip():
        return None
    if key in NUMBERS:
        number = float(str(value).strip().removesuffix("%"))
        if not math.isfinite(number):
            raise ValueError
        return number / 100 if str(value).strip().endswith("%") else number
    if key == "publish_date":
        return date.fromisoformat(str(value))
    text = str(value).strip().casefold()
    if key == "director" and text == "顾抒桐":
        return "tt"
    if key == "is_checked":
        return {"true": "已核对", "false": "未核对", "1": "已核对", "0": "未核对"}.get(text, text)
    return text


def condition(rule):
    key, op = rule["field"], rule["operator"]
    allowed = {"contains", "not_contains", "neq"}
    if key in NUMBERS:
        allowed = {"neq", "gt", "gte", "lt", "lte", "between"}
    elif key == "publish_date":
        allowed = {"before", "after", "between"}
    if key not in FIELDS or op not in allowed | EMPTY | {"eq"}:
        raise ValueError
    if op in EMPTY:
        return key, op, None
    values = rule["value"] if op == "between" else [rule["value"]]
    if not isinstance(values, list) or len(values) != (2 if op == "between" else 1):
        raise ValueError
    if any(isinstance(v, (dict, list)) or (isinstance(v, bool) and key != "is_checked") for v in values):
        raise ValueError
    args = [normalize(key, v) for v in values]
    if None in args or args[0] > args[-1]:
        raise ValueError
    return key, op, args if op == "between" else args[0]


def matches(value, op, target):
    if op in EMPTY:
        return (value is None) == (op == "is_empty")
    if value is None:
        return False
    if op == "between":
        return target[0] <= value <= target[1]
    if op in ("contains", "not_contains"):
        return (target in value) == (op == "contains")
    return COMPARE[op](value, target)


def refine(rows, filters, sorts, project):
    if filters is None and sorts is None:
        return rows
    try:
        spec = json.loads(filters) if filters is not None else {"conditions": []}
        orders = json.loads(sorts) if sorts is not None else []
        logic = spec.get("logic", "and")
        if logic not in ("and", "or") or not isinstance(spec["conditions"], list) or not isinstance(orders, list):
            raise ValueError
        rules = [condition(r) for r in spec["conditions"]]
        for order in orders:
            if order["field"] not in FIELDS or order["order"] not in ("asc", "desc"):
                raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise HTTPException(422, "筛选或排序无效，请检查字段、操作符及取值范围") from None

    keys = {r[0] for r in rules} | {o["field"] for o in orders}
    selected = []
    for row in rows:
        item = project(row)
        item.update(title=item["video_title"] or item["title"], play_count=item["snapshot_play_count"],
                    ranking_status=item["tags"])
        values = {}
        for key in keys:
            try:
                values[key] = normalize(key, item[key])
            except (TypeError, ValueError):
                values[key] = None
        if not rules or (all if logic == "and" else any)(matches(values[k], op, v) for k, op, v in rules):
            selected.append((row, values))
    # 稳定排序，先排最低优先级，每一级空值均置后。
    for order in reversed(orders):
        key = order["field"]
        present = [pair for pair in selected if pair[1][key] is not None]
        present.sort(key=lambda pair: pair[1][key], reverse=order["order"] == "desc")
        selected = present + [pair for pair in selected if pair[1][key] is None]
    return [pair[0] for pair in selected]
