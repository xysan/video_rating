import { ref } from "vue";

export const themes = [
  {
    id: "violet",
    name: "魅影紫",
    rgb: "196,180,255",
    accent: "#e0d6ff",
    glows: ["#7548ec", "#00accb", "#d54a99"],
  },
  {
    id: "cyan",
    name: "极光青",
    rgb: "119,231,244",
    accent: "#baf9ff",
    glows: ["#137fae", "#13ceb1", "#5662ec"],
  },
  {
    id: "pink",
    name: "幻彩粉",
    rgb: "255,170,213",
    accent: "#ffd2ea",
    glows: ["#be488f", "#816aee", "#ef816b"],
  },
  {
    id: "amber",
    name: "鎏金橙",
    rgb: "255,196,121",
    accent: "#ffe1b5",
    glows: ["#ce7534", "#b33f63", "#dd9a42"],
  },
  {
    id: "jade",
    name: "翡翠绿",
    rgb: "120,231,182",
    accent: "#bdffdd",
    glows: ["#138963", "#1c9ab5", "#56bc85"],
  },
];
const key = "nestlehouse.theme";
export const currentTheme = ref("");
export function applyTheme(id, persist = true) {
  const theme = themes.find((t) => t.id === id) || themes[0];
  const root = document.documentElement;
  currentTheme.value = theme.id;
  root.style.setProperty("--theme-rgb", theme.rgb);
  root.style.setProperty("--theme-accent", theme.accent);
  theme.glows.forEach((color, i) =>
    root.style.setProperty("--theme-glow-" + (i + 1), color),
  );
  if (persist) {
    try {
      localStorage.setItem(key, theme.id);
    } catch {
      /* Session-only when browser storage is disabled. */
    }
  }
}
export function initTheme() {
  let saved;
  try {
    saved = localStorage.getItem(key);
  } catch {
    /* Use default palette. */
  }
  applyTheme(saved, false);
}
