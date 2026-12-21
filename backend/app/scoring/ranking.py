import json
import re

PRIORITY = ("每周", "全站", "热门")


def ranking_text(value):
    if isinstance(value, str):
        text = value.strip()
        if text.startswith(("[", "{")):
            try:
                return ranking_text(json.loads(text))
            except ValueError:
                pass
        return text
    if isinstance(value, dict):
        return ranking_text(value.get("value") or value.get("text") or value.get("name"))
    if isinstance(value, list):
        return "、".join(filter(None, map(ranking_text, value)))
    return ""


def ranking_field(source, configured=None):
    keys = (configured, "排行", "榜单", "tags", "ranking", "ranking_status")
    values = [source[k] for k in dict.fromkeys(keys) if k and source.get(k) is not None]
    if not values:
        return None
    return "、".join(dict.fromkeys(filter(None, map(ranking_text, values))))


def ranking_rates(settings):
    if isinstance(settings, dict):
        settings = [{"tag": k, "score": v} for k, v in settings.items()]
    if not isinstance(settings, list) or len(settings) != len(PRIORITY):
        return {}
    rates = {}
    for item in settings:
        if not isinstance(item, dict):
            return {}
        label = item.get("tag", item.get("name"))
        key = next((k for k in PRIORITY if k in str(label)), None)
        if not key or key in rates:
            return {}
        rates[key] = item.get("score", item.get("bonus"))
    return rates


def ranking_points(value, settings):
    text = ranking_text(value)
    rates = ranking_rates(settings)
    return next((rates[key] for key in PRIORITY if key in text), 0)


def matched_ranking(value):
    """Return one display label without changing the stored scoring input."""
    text = ranking_text(value)
    tier = next((key for key in PRIORITY if key in text), None)
    if tier == "每周":
        issue = re.search(r"第\s*(\d+)\s*期\s*每周", text)
        return f"第{issue[1]}期每周必看" if issue else "每周必看"
    if tier == "全站":
        ranks = re.findall(r"全站(?:排行榜|排行|榜)?\s*(?:最高)?\s*第?\s*(\d+)\s*名", text)
        return f"全站排行榜最高第{min(map(int, ranks))}名" if ranks else "全站"
    if tier == "热门":
        return next(part.strip() for part in re.split(r"[、,，;；|\n]+", text) if "热门" in part)
    return "未上榜"
