# 电视 WebView 看板兼容层

修改前回滚点：2144ddb，修改前工作区干净，与远程跟踪分支一致。

缺少 container-type、cqw/cqh、aspect-ratio 或 ResizeObserver 时，自动启用独立 dashboard--legacy 样式。正常浏览器保持原样。兼容分支实测面板尺寸，计算卡片、封面、奖牌和文字，保留单行轮播与全屏。没有 ResizeObserver 时使用事件和 500ms 测量兜底，退出页面清理全部监听。

可用看板 URL 参数 ?dashboardLegacy=1 强制测试。没有新增依赖、环境变量、API 或数据库变更。

## 验证（2026-12-09）

- 35 项 Vitest 测试及生产构建通过。
- 相同模拟视频与封面数据：1280×720、1440×900、1920×1080 下，看板节点 offset 尺寸和采样排版样式与 2144ddb 相同。测试禁用远程字体，双方使用相同备用字体。
- CSS 能力检测强制失败且禁用 ResizeObserver：960×540、1280×720、1920×1080 下无页面溢出，底部信息完整，奖牌正常。
- 手动首尾切换、7 秒自动播放、浏览器进入全屏通过。
- 上述为 Chromium 兼容分支模拟测试，仍需电视旧 WebView 真机确认。

## 部署及回滚

拉取代码后执行：

```bash
docker compose up -d --build --no-deps frontend
```

电视重新加载，必要时清理站点缓存。回滚时使用 git revert 撤销本次独立提交，再重建 frontend，不影响数据库。
