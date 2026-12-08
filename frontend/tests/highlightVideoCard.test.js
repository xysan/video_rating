import { describe, expect, it } from "vitest";
import { createSSRApp } from "vue";
import { renderToString } from "vue/server-renderer";
import HighlightVideoCard from "../src/components/dashboard/HighlightVideoCard.vue";

describe("高光卡片组件边界", () => {
  it("保留 article 根节点、原图奖牌及激活状态", async () => {
    const html = await renderToString(createSSRApp(HighlightVideoCard, {
      video: { title: "测试视频", up_name: "测试UP", score: 0 }, rank: 3, active: true,
    }));
    expect(html).toMatch(/^<article class="rank-card rank-active">/);
    expect(html).toContain('/medals/medal-3.png');
    expect(html).toContain('第3名奖牌');
    expect(html).toContain('0.00');
    expect(html).toContain('测试UP');
  });
  it("缺失分数保留占位，不误显示零分或激活样式", async () => {
    const html = await renderToString(createSSRApp(HighlightVideoCard, {
      video: { title: "测试视频", score: null }, rank: 1,
    }));
    expect(html).not.toContain('rank-active');
    expect(html).toContain('—');
    expect(html).not.toContain('0.00');
  });
});
