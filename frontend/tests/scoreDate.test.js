import { describe, expect, it } from "vitest";
import { parseScoreDate } from "../src/components/ui/scoreDate";
describe("得分页日期输入", () => {
  it.each(["2024-02-29", "2024/02/29", "20240229", " 2024/2/29 "])(
    "规范化 %s",
    (text) => expect(parseScoreDate(text)).toBe("2024-02-29"),
  );
  it.each(["20250229", "2024/13/01", "2024-04-31", "202412", ""])(
    "拒绝无效或不完整日期 %s",
    (text) => expect(parseScoreDate(text)).toBe(""),
  );
});
