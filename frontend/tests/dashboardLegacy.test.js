import { describe, it, expect } from 'vitest';
import { needsLegacyDashboard, legacyRailLayout } from '../src/utils/dashboardLegacy';
describe('电视内核兼容模式', () => {
  it('现代浏览器保持正常模式，缺失任何必要 CSS 能力才降级', () => {
    expect(needsLegacyDashboard({ supports: () => true })).toBe(false);
    expect(needsLegacyDashboard({})).toBe(true);
    for (const missing of ['size', '1cqw', '1cqh', '1.05']) {
      expect(needsLegacyDashboard({ supports: (_, value) => value !== missing })).toBe(true);
    }
  });
  it.each([[1920, 400], [1280, 240], [900, 180], [320, 500], [3840, 800]])(
    '%i × %i 单行卡片保留比例、不溢出并上下居中', (width, height) => {
      const result = legacyRailLayout(width, height);
      expect(result.cardWidth / result.cardHeight).toBeCloseTo(1.05);
      expect(result.cardHeight).toBeLessThanOrEqual(height * 0.88);
      expect(result.cardWidth).toBeLessThanOrEqual(result.slotWidth + 0.001);
      expect(result.slotWidth).toBeCloseTo(result.cardWidth);
      expect(result.slotWidth * result.columns + 8 * (result.columns - 1)).toBeLessThanOrEqual(width + 0.001);
    });
});

