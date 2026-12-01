from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import logging
import re
import random
import time
from threading import Lock

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from app.api.video_data import extract_bv
from app.models import VideoSnapshot
from app.config import get_settings

from app.video_scope import video_scope

VIDEO_CACHE = {}
_cache_lock = Lock()
logger = logging.getLogger(__name__)


def get_cached_video(bv_id):
    with _cache_lock:
        return deepcopy(VIDEO_CACHE.get(bv_id))


def fetch_video(bv_id, client):
    if not re.fullmatch(r"BV[0-9A-Za-z]{10}", bv_id):
        raise ValueError("无效 BV 号")
    time.sleep(random.uniform(0.1, 0.5))
    response = client.get("https://api.bilibili.com/x/web-interface/view", params={"bvid": bv_id})
    # 仅对 412 重试一次，最终失败交由现有批次边界记录并跳过。
    if response.status_code == 412:
        time.sleep(1)
        response = client.get("https://api.bilibili.com/x/web-interface/view", params={"bvid": bv_id})
    response.raise_for_status()
    body = response.json()
    if body.get("code") != 0:
        raise ValueError(f"B站错误 code={body.get('code')} message={str(body.get('message'))[:200]}")
    data = body["data"]
    stat = data["stat"]
    result = {"bv_id": bv_id, "cover_url": data.get("pic"), "title": data["title"], "up_name": data["owner"]["name"], "publish_date": datetime.fromtimestamp(data["pubdate"], timezone.utc).isoformat(), "cached_at": datetime.now(timezone.utc).isoformat()}
    for target, source in {"play_count":"view", "like_count":"like", "coin_count":"coin", "favorite_count":"favorite", "comment_count":"reply", "share_count":"share", "danmaku_count":"danmaku"}.items():
        result[target] = stat.get(source)
    # 原样提供官方响应中的当前及历史排名，不将历史上榜伪装为当前热门。
    result["ranking_status"] = {"current_rank": stat.get("now_rank"), "historical_rank": stat.get("his_rank")}
    return result


def crawl_videos(bv_ids, client=None):
    def run(http):
        result = {}
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = {pool.submit(fetch_video, bv, http): bv for bv in set(bv_ids) if bv}
            for future in as_completed(futures):
                bv = futures[future]
                try:
                    result[bv] = future.result()
                except Exception as exc:
                    logger.warning("B站抓取失败 bv=%s reason=%s", bv, str(exc)[:300])
        return result
    if client is not None:
        return run(client)
    settings = get_settings()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Referer": "https://www.bilibili.com/",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    cookie = settings.BILIBILI_COOKIE
    if cookie:
        headers["Cookie"] = cookie
    with httpx.Client(timeout=15, headers=headers) as http:
        return run(http)


def crawl_snapshot_query(today=None):
    # 定时与手动刷新共用范围；日期边界使用北京时间，保留全局排除规则。
    today = today or datetime.now(timezone(timedelta(hours=8))).date()
    return select(VideoSnapshot.raw_payload).where(
        *video_scope(),
        VideoSnapshot.publish_date >= today - timedelta(days=30),
        VideoSnapshot.publish_date <= today,
    )


class BilibiliCacheService:
    def __init__(self, session_factory):
        self.session_factory = session_factory
        self.scheduler = BackgroundScheduler(timezone="UTC")
        self.refresh_lock = Lock()

    def refresh(self):
        if not self.refresh_lock.acquire(blocking=False):
            return {"status": "busy"}
        try:
            with self.session_factory() as session:
                ids = {extract_bv(raw) for raw in session.scalars(crawl_snapshot_query())}
            ids.discard(None)
            results = crawl_videos(ids)
            # 每轮替换，失败或已删除视频不会无限展示旧缓存。
            with _cache_lock:
                VIDEO_CACHE.clear()
                VIDEO_CACHE.update(results)
            logger.info("B站缓存刷新 requested=%s cached=%s", len(ids), len(results))
            return {"status": "success" if len(ids) == len(results) else "partial_success"}
        except Exception as exc:
            logger.error("B站缓存刷新失败 type=%s", type(exc).__name__)
            return {"status": "failed"}
        finally:
            self.refresh_lock.release()

    def start(self):
        self.scheduler.add_job(self.refresh, "interval", days=1, next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
        self.scheduler.start()

    def close(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=True)
