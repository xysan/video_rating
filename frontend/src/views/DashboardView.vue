<script setup>
import SiteFooter from "../components/ui/SiteFooter.vue";
import ThemeTools from "../components/ui/ThemeTools.vue";
import {
  computed,
  ref,
  watch,
  nextTick,
  onMounted,
  onBeforeUnmount,
} from "vue";
import {
  PhArrowClockwise,
  PhArrowLeft,
  PhArrowRight,
  PhPause,
  PhPlay,
  PhTrophy,
  PhCornersOut,
  PhCornersIn,
} from "@phosphor-icons/vue";
import { api } from "../api/client";
import { toast } from "../components/ui/toast";
import DashboardSection from "../components/dashboard/DashboardSection.vue";
import AppButton from "../components/ui/AppButton.vue";
import VideoCard from "../components/dashboard/VideoCard.vue";
import HighlightVideoCard from "../components/dashboard/HighlightVideoCard.vue";
import "../styles/dashboard.css";
import "../styles/dashboard-legacy.css";
import { needsLegacyDashboard, installLegacyDashboard } from "../utils/dashboardLegacy";
const legacy = needsLegacyDashboard() || typeof ResizeObserver !== "function" || new URLSearchParams(window.location.search).get("dashboardLegacy") === "1";
const dashboardRoot = ref(null);
let stopLegacy;
import { isDashboardFullscreen as fullscreen } from "../auth/dashboardFullscreen";
const activeRank = ref(0);
let rankTimer;
async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    error.value = "浏览器未允许全屏，请使用浏览器全屏功能";
  }
}
function fullscreenChanged() {
  fullscreen.value = !!document.fullscreenElement;
}
const data = ref({ top_videos: [], videos: [] });
const loading = ref(true),
  refreshing = ref(false),
  error = ref(""),
  updated = ref(null);
const now = ref(new Date()),
  rail = ref(null),
  paused = ref(false),
  interacting = ref(false),
  reduced = ref(false);
const dateText = computed(() =>
  new Intl.DateTimeFormat("zh-CN", {
    month: "long",
    day: "numeric",
    weekday: "long",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(now.value),
);
const top = computed(() => data.value.top_videos.slice(0, 5));
const videos = computed(() =>
  [...data.value.videos].sort(
    (a, b) =>
      (b.publish_date || "").localeCompare(a.publish_date || "") ||
      (b.id || 0) - (a.id || 0),
  ),
);
const pageIndex = ref(0);
const columns = ref(1);
const track = ref(null);
const cardWidth = ref(0);
const step = ref(0);
const direction = ref(0);
const animating = ref(false);
let animationTimer;
const visibleVideos = computed(() => {
  const items = videos.value;
  if (!items.length) return [];
  // 视口两侧各保留一张，切换结束后重排，首尾无需反向回滚。
  return Array.from({ length: columns.value + 2 }, (_, i) =>
    items[((pageIndex.value + i - 1) % items.length + items.length) % items.length]);
});
function finishMove() {
  clearTimeout(animationTimer);
  if (!animating.value) return;
  pageIndex.value = (pageIndex.value + direction.value + videos.value.length) % videos.value.length;
  animating.value = false;
  direction.value = 0;
}
let gridObserver;
watch(rail, (element) => {
  gridObserver?.disconnect();
  if (!element || legacy || typeof ResizeObserver !== "function") return;
  gridObserver = new ResizeObserver(() => {
    finishMove();
    const style = getComputedStyle(element);
    const tracks = style.gridTemplateColumns.split(" ").filter(Boolean);
    columns.value = tracks.length || 1;
    cardWidth.value = parseFloat(tracks[0]) || element.clientWidth;
    step.value = cardWidth.value + (parseFloat(style.columnGap) || 0);
  });
  gridObserver.observe(element);
});
function resetAutoplay() {
  clearInterval(slideTimer);
  if (!paused.value && videos.value.length > 1) {
    slideTimer = setInterval(() => {
      if (!document.hidden && !interacting.value) move(1);
    }, 7000);
  }
}
watch(paused, resetAutoplay);
watch(videos, async () => {
  await nextTick();
  finishMove();
  pageIndex.value = 0;
  resetAutoplay();
});
let controller, clockTimer, refreshTimer, slideTimer, motion;
async function refresh(force = false) {
  if (refreshing.value) return;
  refreshing.value = true;
  controller = new AbortController();
  try {
    let job;
    if (force === true) {
      job = (await api.post("/api/refresh-all", {}, { signal: controller.signal })).data;
      while (job.status === "running") {
        await new Promise(resolve => setTimeout(resolve, 1000));
        job = (await api.get(`/api/refresh-all/${job.id}`, { signal: controller.signal })).data;
      }
      if (job.status === "failed") throw new Error(job.message);
    }
    const result = await api.get("/api/member/dashboard", {
      signal: controller.signal,
    });
    if (
      !Array.isArray(result.data.top_videos) ||
      !Array.isArray(result.data.videos)
    )
      throw new Error("看板响应格式异常");
    data.value = result.data;
    updated.value = new Date();
    error.value = "";
    if (job) toast(job.message, job.status === "success" ? "success" : "warning");
  } catch (err) {
    if (err.code !== "ERR_CANCELED") {
      if (force === true) toast("数据同步或更新失败，请稍后重试", "error");
      error.value = updated.value
        ? "刷新失败，正在显示上次成功获取的数据"
        : "暂时无法加载看板，请重试";
    }
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}
function manualMove(delta) {
  paused.value = true;
  move(delta);
}
function move(delta) {
  if (animating.value || videos.value.length < 2) return;
  const nodes = track.value?.children;
  if (!nodes?.length) return;
  // 每次读取实际卡片槽位及间距，兼容窗口缩放和全屏切换。
  step.value = nodes[0].getBoundingClientRect().width +
    (legacy ? 8 : (parseFloat(getComputedStyle(track.value).columnGap) || 0));
  direction.value = delta;
  animating.value = true;
  animationTimer = setTimeout(finishMove, reduced.value ? 0 : 460);
}
function motionChanged(event) {
  reduced.value = event.matches;
}
onMounted(() => {
  if (legacy) stopLegacy = installLegacyDashboard(dashboardRoot.value, (count, width, distance) => {
    if (columns.value !== count || Math.abs(cardWidth.value - width) > 0.01) finishMove();
    columns.value = count; cardWidth.value = width; step.value = distance;
  });
  rankTimer = setInterval(() => { if (top.value.length) activeRank.value = (activeRank.value + 1) % top.value.length; }, 4000);
  document.addEventListener("fullscreenchange", fullscreenChanged);
  motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  reduced.value = motion.matches;
  if (motion.addEventListener) motion.addEventListener("change", motionChanged);
  else motion.addListener(motionChanged);
  refresh();
  clockTimer = setInterval(() => {
    now.value = new Date();
  }, 1000);
  refreshTimer = setInterval(() => {
    if (!document.hidden) refresh();
  }, 60000);
});
onBeforeUnmount(() => {
  stopLegacy?.();
  fullscreen.value = false;
  clearInterval(rankTimer);
  controller?.abort();
  gridObserver?.disconnect();
  clearTimeout(animationTimer);
  document.removeEventListener("fullscreenchange", fullscreenChanged);
  [clockTimer, refreshTimer, slideTimer].forEach(clearInterval);
  if (motion?.removeEventListener) motion.removeEventListener("change", motionChanged);
  else motion?.removeListener(motionChanged);
});
</script>
<template>
  <section ref="dashboardRoot" class="dashboard" :class="{ 'dashboard--legacy': legacy }" :aria-busy="loading">
    <header class="dashboard-heading">
      <span class="dashboard-breadcrumb">工作空间 <span class="breadcrumb-separator">/</span> 数据看板</span>
      <div class="dashboard-tools">
        <button
          type="button"
          class="rail-button"
          :title="fullscreen ? '退出全屏' : '全屏'"
          :aria-label="fullscreen ? '退出全屏' : '全屏'"
          @click="toggleFullscreen"
        >
          <PhCornersIn v-if="fullscreen" /><PhCornersOut v-else />
        </button>
        <AppButton
          variant="secondary"
          :loading="refreshing"
          class="dashboard-refresh"
          aria-label="刷新看板"
          @click="refresh(true)"
          ><PhArrowClockwise v-if="!refreshing" />刷新</AppButton
        >
        <time :datetime="now.toISOString()">{{ dateText }}</time>
      </div>
      <ThemeTools />
    </header>
    <p v-if="error" class="dashboard-notice" role="alert">
      {{ error
      }}<button @click="refresh(true)" :disabled="refreshing">重新加载</button>
    </p>
    <div class="dashboard-zones">
      <DashboardSection class="leaderboard" labelledby="ranking-title">
        <template #heading>
          <div>
            <span class="section-kicker">THE TOP FIVE</span>
            <h2 id="ranking-title">
              <PhTrophy aria-hidden="true" />近30天高光作品
            </h2>
          </div>
          <span class="section-note">近 30 天 · 综合得分排名</span>
        </template>
        <div v-if="loading" class="ranking-grid" aria-label="排行榜加载中">
          <div v-for="n in 5" :key="n" class="rank-skeleton skeleton" />
        </div>
        <TransitionGroup
          v-else-if="top.length"
          name="rank"
          tag="ol"
          class="ranking-grid"
        >
          <li
            v-for="(video, index) in top"
            :key="`${video.up_name}-${video.video_title || video.title}`"
            class="rank-slot"
          >
            <HighlightVideoCard :video="video" :rank="index + 1" :active="activeRank === index" />
          </li>
        </TransitionGroup>
        <div v-else class="dashboard-empty">
          <PhTrophy aria-hidden="true" />
          <p>{{ error ? "排行榜暂不可用" : "高光时刻，正在酝酿" }}</p>
          <span>{{
            error ? "请重试获取真实数据" : "近 30 天暂无已评分作品"
          }}</span>
        </div>
      </DashboardSection>
      <DashboardSection class="video-section" labelledby="video-title">
        <template #heading>
          <div>
            <span class="section-kicker">LATEST RELEASES</span>
            <h2 id="video-title">
              近30天发布视频一览
              <span class="video-total"
                >{{ loading ? "—" : videos.length }} 部</span
              >
            </h2>
          </div>
          <div class="rail-controls">
            <span class="section-note">第 {{ pageIndex + 1 }} / {{ videos.length }} 部</span
            ><button
              class="rail-button"
              :disabled="videos.length < 2"
              :aria-label="paused ? '开启自动轮播' : '暂停自动轮播'"
              :aria-pressed="!paused"
              @click="paused = !paused"
            >
              <PhPlay v-if="paused" /><PhPause v-else /></button
            ><button
              class="rail-button"
              aria-label="上一组视频"
              :disabled="!videos.length"
              @click="manualMove(-1)"
            >
              <PhArrowLeft /></button
            ><button
              class="rail-button"
              aria-label="下一组视频"
              :disabled="!videos.length"
              @click="manualMove(1)"
            >
              <PhArrowRight />
            </button>
          </div>
        </template>
        <div v-if="loading" class="video-rail" aria-label="视频加载中">
          <div v-for="n in 5" :key="n" class="video-skeleton skeleton" />
        </div>
        <div
          v-else-if="videos.length"
          ref="rail"
          class="video-rail"

          role="region"
          aria-label="近30天视频，使用上方按钮切换视频"
          @mouseenter="interacting = true"
          @mouseleave="interacting = false"
          @touchstart.passive="paused = true"
          @wheel.passive="paused = true"
        >
          <div ref="track" class="video-track"
            :class="{ 'is-moving': animating && !reduced }"
            :style="{ '--carousel-width': `${cardWidth}px`, transform: `translateX(${-step * (1 + direction)}px)` }"
            @transitionend.self="finishMove">
            <div v-for="(video, index) in visibleVideos" :key="index" class="video-slot"
              :aria-hidden="index === 0 || index === columns + 1"
              :tabindex="index > 0 && index <= columns ? 0 : -1"
              @focusin="paused = true">
              <VideoCard :video="video" />
            </div>
          </div>
        </div>
        <div v-else class="dashboard-empty">
          <p>{{ error ? "视频暂不可用" : "近 30 天暂无发布记录" }}</p>
          <span>同步到真实视频后，将在这里展示</span>
        </div>
      </DashboardSection>
    </div>
    <footer class="dashboard-footnote">
      <span>近 30 天发布 · 发布满 15 天后得出最终评分</span
      ><span
        >{{
          updated
            ? `最近更新 ${updated.toLocaleTimeString("zh-CN", { hour12: false })}`
            : "等待数据"
        }}
        · 每天刷新</span
      >
    </footer>
    <SiteFooter />
  </section>
</template>
