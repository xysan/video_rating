export function parseScoreDate(text) {
  const match = /^(\d{4})(?:[-/](\d{1,2})[-/](\d{1,2})|(\d{2})(\d{2}))$/.exec(
    text?.trim() || "",
  );
  if (!match) return "";
  const year = Number(match[1]),
    month = Number(match[2] || match[4]),
    day = Number(match[3] || match[5]);
  const date = new Date(year, month - 1, day);
  if (
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day
  )
    return "";
  return [
    year,
    String(month).padStart(2, "0"),
    String(day).padStart(2, "0"),
  ].join("-");
}
