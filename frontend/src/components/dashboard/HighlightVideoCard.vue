<script setup>
import VideoCover from "./VideoCover.vue";
import VideoMetrics from "./VideoMetrics.vue";
import { scoreOf, titleOf } from "../../utils/dashboard";
defineProps({
  video: { type: Object, required: true },
  rank: { type: Number, required: true },
  active: { type: Boolean, default: false },
});
</script>
<template>
  <article class="rank-card" :class="{ 'rank-active': active }">
    <VideoCover :src="video.cover_url" :alt="titleOf(video)" />
    <img
      class="rank-medal"
      :src="'/medals/medal-' + rank + '.png'"
      :alt="`第${rank}名奖牌`"
    />
    <div class="rank-info">
      <h3 :title="titleOf(video)">{{ titleOf(video) }}</h3>
      <VideoMetrics :video="video" />
      <div>
        <span :title="video.up_name">{{ video.up_name }}</span
        ><strong
          >{{ scoreOf(video)?.toFixed(2) ?? "—" }}<small>分</small></strong
        >
      </div>
    </div>
  </article>
</template>
