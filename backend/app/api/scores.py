from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from pydantic import BaseModel, StrictBool
from typing import Literal
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_admin
from app.database import get_session
from app.models import Score, VideoSnapshot
from app.api.video_data import field, decode_field, flatten, extract_bv
from app.scoring.calculator import parse_metric_value
from app.sync.bilibili_crawler import get_cached_video

from app.video_scope import video_scope
from app.api.score_rules import refine

router = APIRouter()
PUBLIC_FIELDS = ("BV号", "标题", "编导", "播放量", "3s跳出率", "播转粉率", "互动率", "平均播放进度", "排行", "制作难度", "时效情况", "投流情况")


def query_scores(admin=False):
    # 多算法版本仅选择最近一次计算结果，避免同一视频重复展示。
    latest = select(Score.id.label("score_id"), Score.video_snapshot_id.label("snapshot_id"), func.row_number().over(partition_by=Score.video_snapshot_id, order_by=(Score.calculated_at.desc(), Score.id.desc())).label("rn")).subquery()
    columns = [VideoSnapshot.is_checked, VideoSnapshot.id, VideoSnapshot.up_name, VideoSnapshot.video_title, VideoSnapshot.publish_date, Score.score.label("total_score"), Score.algorithm_version]
    columns.extend(field(name) for name in PUBLIC_FIELDS)
    if admin:
        columns.extend([Score.score_detail, VideoSnapshot.raw_payload])
    return select(*columns).select_from(VideoSnapshot).outerjoin(latest, (latest.c.rn == 1) & (latest.c.snapshot_id == VideoSnapshot.id)).outerjoin(Score, Score.id == latest.c.score_id).where(*video_scope())


def director_label(value):
    # 展示别名同时用于筛选匹配，数据库保留原姓名。
    return "tt" if value == "顾抒桐" else value


REQUIRED_VIDEO_FIELDS = ("播放量", "互动率", "3s跳出率", "平均播放进度", "播转粉率", "制作难度", "时效情况", "投流情况")


def has_missing_data(row):
    # 使用飞书快照原值，确保数字 0 和暂定分中的缺失占位不会混淆。
    return any(not flatten(decode_field(row[name])).strip() for name in REQUIRED_VIDEO_FIELDS)


def filtered_rows(session, admin=False, up_name=None, date_from=None, date_to=None, director=None, up_names=None, directors=None, is_published_15_days=False, sort_by="publish_date", sort_order="desc", unchecked_only=False, filters=None, sorts=None, missing_data_only=False):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "开始日期不能晚于结束日期")
    query = query_scores(admin)
    if unchecked_only:
        query = query.where(VideoSnapshot.is_checked.is_(False))
    if up_name:
        query = query.where(VideoSnapshot.up_name == up_name)
    if up_names:
        query = query.where(VideoSnapshot.up_name.in_(up_names))
    if is_published_15_days:
        cutoff = datetime.now(timezone(timedelta(hours=8))).date() - timedelta(days=15)
        query = query.where(VideoSnapshot.publish_date <= cutoff)
    if date_from:
        query = query.where(VideoSnapshot.publish_date >= date_from)
    if date_to:
        query = query.where(VideoSnapshot.publish_date < date_to + timedelta(days=1))
    column = Score.score if sort_by == "total_score" else VideoSnapshot.publish_date
    order = column.asc() if sort_order == "asc" else column.desc()
    rows = session.execute(query.order_by(column.is_(None), order, VideoSnapshot.id.desc())).mappings().all()
    # 编导在嵌套 JSON 中，准确解析后筛选再分页，避免误匹配其它原始字段。
    if director:
        rows = [row for row in rows if director_label(director) == director_label(flatten(decode_field(row["编导"])))]
    if directors:
        rows = [row for row in rows if director_label(flatten(decode_field(row["编导"]))) in {director_label(value) for value in directors}]
    if missing_data_only:
        rows = [row for row in rows if has_missing_data(row)]
    return refine(rows, filters, sorts, public_video)


def public_video(row):
    raw = {"fields": {name: decode_field(row[name]) for name in PUBLIC_FIELDS}}
    bv = extract_bv(raw)
    cache = get_cached_video(bv) or {}
    result = {key: row[key] for key in ("id", "up_name", "video_title", "publish_date", "total_score", "algorithm_version", "is_checked")}
    result.update(bv_id=bv, cover_url=cache.get("cover_url"), title=cache.get("title") or row["video_title"], director=flatten(raw["fields"].get("编导")) or None)
    for key in ("play_count", "like_count", "coin_count", "favorite_count", "comment_count", "share_count", "danmaku_count", "ranking_status"):
        result[key] = cache.get(key)
    for target, name in {"snapshot_play_count":"播放量", "jump_3s":"3s跳出率", "convert_rate":"播转粉率", "interact_rate":"互动率", "progress":"平均播放进度"}.items():
        try:
            result[target] = parse_metric_value(flatten(raw["fields"].get(name)))
        except (ValueError, TypeError):
            result[target] = None
    for key, name in {"difficulty":"制作难度", "efficiency":"时效情况", "traffic_ratio":"投流情况", "tags":"排行"}.items():
        result[key] = flatten(raw["fields"].get(name)) or None
    result["score"] = result["total_score"]
    result["is_high_score"] = row["total_score"] is not None and row["total_score"] > 85
    return result


def pagination(rows, page, page_size, admin=False):
    items=[]
    for row in rows[(page-1)*page_size:page*page_size]:
        item=public_video(row)
        if admin:
            item.update(score_detail=row["score_detail"],raw_payload=row["raw_payload"])
        items.append(item)
    return {"items":items,"total":len(rows),"page":page,"page_size":page_size}


def score_filters(filters: str | None = None, sorts: str | None = None,
                  start_date: date | None = None, end_date: date | None = None,
                  up_names: list[str] | None = Query(None), directors: list[str] | None = Query(None),
                  date_from: date | None = None, date_to: date | None = None,
                  is_published_15_days: bool = False, unchecked_only: bool = False, missing_data_only: bool = False,
                  sort_by: Literal["publish_date", "total_score"] = "publish_date",
                  sort_order: Literal["asc", "desc"] = "desc",
                  up_name: str | None = None, director: str | None = None):
    return dict(missing_data_only=missing_data_only, filters=filters, sorts=sorts, unchecked_only=unchecked_only, up_names=up_names, directors=directors, date_from=start_date or date_from, date_to=end_date or date_to,
                is_published_15_days=is_published_15_days, sort_by=sort_by, sort_order=sort_order,
                up_name=up_name, director=director)


@router.get("/api/member/scores", dependencies=[Depends(get_current_user)])
def member_scores(page: int=Query(1,ge=1), page_size: int=Query(20,ge=1,le=100), filters=Depends(score_filters), session: Session=Depends(get_session)):
    return pagination(filtered_rows(session,False,**filters),page,page_size)


@router.get("/api/admin/scores", dependencies=[Depends(require_admin)])
def admin_scores(page: int=Query(1,ge=1), page_size: int=Query(20,ge=1,le=100), filters=Depends(score_filters), session: Session=Depends(get_session)):
    result = pagination(filtered_rows(session,True,**filters),page,page_size,True)
    # 当前基线独立于评分历史，仅向管理员返回。
    from app.scoring.configuration import load_configs
    from app.scoring.ranking import matched_ranking, ranking_field
    configs = load_configs(session)
    for item in result["items"]:
        snapshot = (item.get("score_detail") or {}).get("calculation") or {}
        metrics = snapshot.get("metrics") or {}
        tags = ranking_field(metrics)
        if tags is None:
            payload = item.get("raw_payload") or {}
            tags = ranking_field(payload.get("fields", payload), configs.get("metric_fields", {}).get("tags"))
        item["matched_ranking"] = matched_ranking(tags)
        item["current_standards"] = (item.get("score_detail") or {}).get("calculation", {}).get("standards") or configs.get("up_standards_" + item["up_name"].strip())
    return result


@router.get("/api/scores/filters", dependencies=[Depends(get_current_user)])
def available_filters(session: Session=Depends(get_session)):
    rows=session.execute(select(VideoSnapshot.up_name,field("编导")).where(*video_scope())).all()
    return {"up_names":sorted({r[0] for r in rows if r[0]}), "directors":sorted({director_label(flatten(decode_field(r[1]))) for r in rows if flatten(decode_field(r[1]))})}


@router.get("/api/member/dashboard", dependencies=[Depends(get_current_user)])
def dashboard(session: Session=Depends(get_session)):
    today=datetime.now(timezone(timedelta(hours=8))).date()
    rows=filtered_rows(session,date_from=today-timedelta(days=29),date_to=today)
    cards=[public_video(row) for row in rows]
    # 仅矩阵使用 B 站互动率；高光及评分接口保留飞书指标。
    for card in cards:
        play = card["play_count"]
        counts = [card[key] for key in ("like_count", "coin_count", "favorite_count", "danmaku_count", "share_count", "comment_count")]
        card["interact_rate"] = (0.0 if play == 0 else
                                 sum(counts) / play if play is not None and all(value is not None for value in counts) else None)
    keys=("id","score","total_score","up_name","video_title","cover_url","title","publish_date","director","play_count","interact_rate","comment_count","coin_count","like_count","is_high_score")
    cards=[{key:v[key] for key in keys} for v in cards]
    top=weekly_highlights(session, today)
    return {"top_videos":top,"videos":cards}


def weekly_highlights(session, today, force=False):
    # 缓存在现有配置表中持久化，避免服务重启导致周榜重新排名。
    import json
    from app.models import AlgorithmConfig
    week=(today-timedelta(days=today.weekday())).isoformat()
    key="system_weekly_highlights"
    cached=session.scalar(select(AlgorithmConfig).where(AlgorithmConfig.config_key==key))
    payload=json.loads(cached.config_value) if cached else {}
    # 周内保留有效名次，过期后从当前满 15 天的已评分视频中顺延补位。
    rebuild = force or payload.get("week") != week
    cutoff = max("2026-10-01", (today - timedelta(days=29)).isoformat())
    videos = payload.get("videos", [])
    retained = [] if rebuild else [
        v for v in videos
        if v["up_name"] != "善良的诚哥" and str(v["publish_date"]) >= cutoff
    ]
    if rebuild or len(retained) < 5:
        existing = {v["id"] for v in retained}
        rows = filtered_rows(session, date_from=today-timedelta(days=29), date_to=today-timedelta(days=15))
        eligible = [public_video(row) for row in rows if row["total_score"] is not None]
        candidates = [v for v in eligible if v["id"] not in existing]
        candidates.sort(key=lambda v: (v["score"], v["id"]), reverse=True)
        winners = retained + candidates[:5-len(retained)]
        if not rebuild and winners == videos:
            return videos
        keys=("id","score","up_name","video_title","cover_url","title","publish_date","play_count","interact_rate","comment_count","coin_count","like_count")
        payload={"week":week,"videos":[{k:v[k] for k in keys} for v in winners]}
        if cached is None:
            cached=AlgorithmConfig(config_key=key);session.add(cached)
        cached.config_value=json.dumps(payload,ensure_ascii=False,default=str)
        session.commit()
    return payload["videos"]


class CheckUpdate(BaseModel):
    is_checked: StrictBool


@router.put("/api/admin/videos/{video_id}/check", dependencies=[Depends(require_admin)])
def update_check(video_id: int, body: CheckUpdate, session: Session = Depends(get_session)):
    video = session.scalar(select(VideoSnapshot).where(VideoSnapshot.id == video_id, *video_scope()))
    if video is None:
        raise HTTPException(404, "视频不存在")
    video.is_checked = body.is_checked
    session.commit()
    return {"id": video.id, "is_checked": video.is_checked}
