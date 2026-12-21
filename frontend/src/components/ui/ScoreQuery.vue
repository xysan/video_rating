<script setup>
import { parseScoreDate } from "./scoreDate";
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from "vue";
import {
  PhFunnel,
  PhSortAscending,
  PhCalendarBlank,
  PhArrowCounterClockwise,
} from "@phosphor-icons/vue";
import GlassPicker from "./GlassPicker.vue";
import GlassPanel from "./GlassPanel.vue";

import AppButton from "./AppButton.vue";
import { toast } from "./toast";

const props = defineProps(["items", "query", "options", "admin", "exporting"]);
const emit = defineEmits(["change", "reset", "download"]);
const names = {
  title: "标题",
  up_name: "UP主",
  director: "编导",
  publish_date: "发布日期",
  total_score: "综合得分",
  play_count: "播放量",
  interact_rate: "互动率",
  jump_3s: "3s跳出率",
  progress: "平均播放进度",
  convert_rate: "播转粉率",
  traffic_ratio: "投流比例",
  is_checked: "绩效核对",
  difficulty: "制作难度",
  efficiency: "时效情况",
  tags: "榜单",
};
const labels = {
  eq: "等于",
  neq: "不等于",
  contains: "包含",
  not_contains: "不包含",
  gt: "大于",
  lt: "小于",
  gte: "大于等于",
  lte: "小于等于",
  between: "介于",
  before: "早于",
  after: "晚于",
  is_empty: "为空",
  is_not_empty: "不为空",
};
const choices = (obj) =>
  Object.entries(obj).map(([value, label]) => ({ value, label }));
const fields = choices(names);
const ratio = (key) =>
  [
    "interact_rate",
    "jump_3s",
    "progress",
    "convert_rate",
    "traffic_ratio",
  ].includes(key);
const numeric = (key) =>
  ratio(key) || ["total_score", "play_count"].includes(key);
function operators(key) {
  const keys = numeric(key)
    ? ["eq", "neq", "gt", "lt", "gte", "lte", "between"]
    : key === "publish_date"
      ? ["eq", "before", "after", "between"]
      : ["eq", "neq", "contains", "not_contains"];
  return [...keys, "is_empty", "is_not_empty"].map((value) => ({
    value,
    label: labels[value],
  }));
}
function presets(row) {
  if (row.field === "is_checked")
    return choices({ true: "已核对", false: "未核对" });

  const defaults = {
    up_name: props.options.up_names,
    director: props.options.directors,
    difficulty: ["S", "A", "B"],
    efficiency: ["按时", "推迟1-2天", "推迟2-3天", "推迟3-5天", "推迟5天以上"],
    tags: ["每周必看", "全站", "热门"],
  }[row.field];
  if (!defaults) return null;
  const extras = ["tags", "difficulty", "efficiency"].includes(row.field)
    ? props.items?.flatMap((item) => item[row.field] || []) || []
    : [];
  return [...new Set([...defaults, ...extras].map(String).filter(Boolean))].map(
    (value) => ({ label: value, value }),
  );
}
const panel = ref(""),
  rows = ref([]),
  logic = ref("and"),
  dates = ref([]);
const parse = (key, fallback) =>
  props.query[key] ? JSON.parse(props.query[key]) : fallback;
const count = computed(() => parse("filters", {}).conditions?.length || 0);
const sorting = computed(() => parse("sorts", []).length);
const titles = { filters: "筛选", sorts: "排序", range: "时间" };
function add() {
  const field =
    panel.value === "sorts"
      ? fields.find((f) => !rows.value.some((r) => r.field === f.value))?.value
      : "up_name";
  if (field)
    rows.value.push({ field, order: "desc", operator: "eq", values: ["", ""] });
}

const anchor = ref(null),
  popup = ref(null);
function align() {
  if (!popup.value || !anchor.value) return;
  const box = anchor.value.getBoundingClientRect();
  const left = Math.max(
    10,
    Math.min(
      box.left,
      document.documentElement.clientWidth - popup.value.offsetWidth - 10,
    ),
  );
  popup.value.style.left = left + window.scrollX + "px";
  popup.value.style.top = box.bottom + 8 + window.scrollY + "px";
  popup.value.style.maxHeight =
    Math.max(100, window.innerHeight - box.bottom - 20) + "px";
}
function dismiss(e) {
  if (
    panel.value &&
    !popup.value?.contains(e.target) &&
    !anchor.value?.contains(e.target)
  )
    panel.value = "";
}
function escape(e) {
  if (e.key === "Escape" && panel.value) {
    panel.value = "";
    anchor.value?.focus();
  }
}
onMounted(() => {
  document.addEventListener("pointerdown", dismiss);
  document.addEventListener("keydown", escape);
  window.addEventListener("resize", align);
  window.addEventListener("scroll", align, true);
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", dismiss);
  document.removeEventListener("keydown", escape);
  window.removeEventListener("resize", align);
  window.removeEventListener("scroll", align, true);
});
function open(key, event) {
  if (panel.value === key) {
    panel.value = "";
    return;
  }
  anchor.value = event.currentTarget;
  panel.value = key;
  nextTick(align);
  dates.value = [props.query.start_date, props.query.end_date];
  const spec = parse("filters", { logic: "and", conditions: [] });
  logic.value = spec.logic;
  rows.value =
    key === "filters"
      ? spec.conditions.map((r) => ({
          ...r,
          values: [r.value ?? ""]
            .flat()
            .map((v) =>
              ratio(r.field) ? String(v).replace(/%$/, "") : String(v),
            ),
        }))
      : parse("sorts", []);
}
function apply() {
  const key = panel.value;
  if (key === "range") {
    const [start_date, end_date] = dates.value.map(parseScoreDate);
    if (dates.value.some((v) => v && !parseScoreDate(v)))
      return toast("请输入有效日期，例如 2026-12-01", "error");
    if (start_date && end_date && start_date > end_date)
      return toast("开始日期不能晚于结束日期", "error");
    emit("change", { start_date, end_date });
  } else if (key === "sorts") {
    if (new Set(rows.value.map((r) => r.field)).size !== rows.value.length)
      return toast("请勿重复选择排序字段", "error");
    emit("change", {
      sorts: rows.value.length
        ? JSON.stringify(
            rows.value.map(({ field, order }) => ({ field, order })),
          )
        : "",
    });
  } else {
    const conditions = [];
    for (const { field, operator, values } of rows.value) {
      const rule = { field, operator };
      if (!operator.endsWith("empty")) {
        const pair = operator === "between";
        const inputs = Array.from({ length: pair ? 2 : 1 }, (_, i) =>
          String(values[i] ?? "").trim(),
        );
        if (
          inputs.some(
            (v) => !v || (numeric(field) && !Number.isFinite(Number(v))),
          )
        )
          return toast("请填写有效的筛选值", "error");
        if (field === "publish_date" && inputs.some((v) => !parseScoreDate(v)))
          return toast("请输入有效的发布日期", "error");
        const vals =
          field === "publish_date"
            ? inputs.map(parseScoreDate)
            : inputs.map((v) => (numeric(field) ? Number(v) : v));
        if (pair && vals[0] > vals[1])
          return toast("区间起点不能大于终点", "error");
        const encoded = ratio(field) ? vals.map((v) => v + "%") : vals;
        rule.value = pair ? encoded : encoded[0];
      }
      conditions.push(rule);
    }
    emit("change", {
      filters: conditions.length
        ? JSON.stringify({ logic: logic.value, conditions })
        : "",
    });
  }
  panel.value = "";
}
</script>
<template>
  <GlassPanel class="query-bar">
    <button
      :class="{ chosen: count }"
      :aria-expanded="panel === 'filters'"
      @click="open('filters', $event)"
    >
      <PhFunnel />筛选 {{ count || "" }}
    </button>
    <button
      :class="{ chosen: query.start_date || query.end_date }"
      :aria-expanded="panel === 'range'"
      @click="open('range', $event)"
    >
      <PhCalendarBlank />{{
        query.start_date || query.end_date
          ? (query.start_date || "不限") + " 至 " + (query.end_date || "不限")
          : "时间"
      }}
    </button>
    <button
      :class="{ chosen: sorting }"
      :aria-expanded="panel === 'sorts'"
      @click="open('sorts', $event)"
    >
      <PhSortAscending />排序 {{ sorting || "" }}
    </button>
    <label
      v-for="(label, key) in {
        unchecked_only: '仅看未核对绩效',
        is_published_15_days: '发布满15日',
        missing_data_only: '数据缺失',
      }"
      :key="key"
      ><input
        type="checkbox"
        :checked="query[key]"
        @change="emit('change', { [key]: $event.target.checked })"
      />{{ label }}</label
    >
    <button class="clear" @click="emit('reset')">
      <PhArrowCounterClockwise />重置
    </button>
    <details
      v-if="admin"
      class="score-export"
      @keydown.esc="$event.currentTarget.open = false"
      @focusout="
        (e) => {
          if (!e.currentTarget.contains(e.relatedTarget))
            e.currentTarget.open = false;
        }
      "
    >
      <summary>{{ exporting ? "导出中…" : "导出 ▾" }}</summary>
      <div class="picker-popup">
        <button
          v-for="fmt in ['csv', 'xlsx']"
          :key="fmt"
          :disabled="exporting"
          @click="
            $event.currentTarget.closest('details').open = false;
            emit('download', fmt);
          "
        >
          导出为 {{ fmt.toUpperCase() }}
        </button>
      </div>
    </details>
  </GlassPanel>
  <Teleport to="body"
    ><Transition name="score-float">
      <section
        v-if="panel"
        :key="panel"
        ref="popup"
        class="score-pop"
        :class="panel"
        role="dialog"
        :aria-label="titles[panel]"
      >
        <div class="rule-editor">
          <template v-if="panel === 'range'">
            <GlassPicker date label="时间" v-model:range="dates" />
          </template>
          <template v-else-if="panel">
            <div v-if="panel === 'filters'" class="logic">
              符合以下
              <GlassPicker
                floating
                label="匹配方式"
                v-model="logic"
                :options="choices({ and: '所有', or: '任意' })"
              />
              条件
            </div>
            <div v-for="(row, i) in rows" :key="i" class="rule">
              <GlassPicker
                floating
                searchable
                label="字段"
                v-model="row.field"
                :options="fields"
                @update:model-value="
                  row.operator = 'eq';
                  row.values = ['', ''];
                "
              />
              <GlassPicker
                floating
                v-if="panel === 'sorts'"
                label="方向"
                v-model="row.order"
                :options="choices({ asc: '升序', desc: '降序' })"
              />
              <template v-else>
                <GlassPicker
                  floating
                  label="操作符"
                  v-model="row.operator"
                  :options="operators(row.field)"
                  @update:model-value="row.values = ['', '']"
                />
                <div v-if="!row.operator.endsWith('empty')" class="values">
                  <template
                    v-for="n in row.operator === 'between' ? 2 : 1"
                    :key="n"
                  >
                    <span v-if="n === 2">至</span>
                    <GlassPicker
                      floating
                      v-if="row.field === 'publish_date'"
                      date
                      :label="''"
                      v-model="row.values[n - 1]"
                    />
                    <GlassPicker
                      floating
                      v-else-if="presets(row)"
                      searchable
                      :allow-custom="
                        row.field !== 'is_checked' &&
                        (['contains', 'not_contains'].includes(row.operator) ||
                          row.field === 'tags')
                      "
                      label="筛选值"
                      :options="presets(row)"
                      v-model="row.values[n - 1]"
                    />
                    <input
                      v-else
                      v-model="row.values[n - 1]"
                      :type="numeric(row.field) ? 'number' : 'text'"
                      step="any"
                      :aria-label="names[row.field] + '筛选值' + n"
                      :placeholder="ratio(row.field) ? '百分数' : '输入值'"
                    />
                    <span v-if="ratio(row.field)">%</span>
                  </template>
                </div>
              </template>
              <button
                class="remove"
                aria-label="删除规则"
                @click="rows.splice(i, 1)"
              >
                ×
              </button>
            </div>
            <button class="add" @click="add">
              ＋ 添加{{ panel === "filters" ? "条件" : "排序" }}
            </button>
          </template>
        </div>

        <footer>
          <button
            v-if="panel === 'range'"
            class="clear"
            @click="
              dates = ['', ''];
              apply();
            "
          >
            清空
          </button>
          <AppButton variant="secondary" @click="panel = ''">取消</AppButton
          ><AppButton
            :disabled="panel === 'range' && !!dates[0] !== !!dates[1]"
            @click="apply"
            >应用</AppButton
          >
        </footer>
      </section></Transition
    ></Teleport
  >
</template>
<style scoped>
.query-bar,
.query-bar > button,
.query-bar label,
.logic,
.values {
  display: flex;
  align-items: center;
  gap: 0.55rem;
}
.query-bar {
  position: relative;
  z-index: 4;
  flex-wrap: wrap;
  padding: clamp(0.8rem, 1.2vw, 1.3rem);
  gap: 0.75rem 1rem;
  flex: none;
}
.query-bar > button,
.rule-editor input,
.remove,
.add {
  background: var(--color-input);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-small);
  color: var(--color-text);
  padding: 0.65em 0.9em;
  font: inherit;
}
.query-bar > button:hover,
.query-bar .chosen,
.add,
.score-export summary {
  color: var(--color-brand);
  cursor: pointer;
}

.query-bar input[type="checkbox"] {
  accent-color: var(--color-brand);
}
.score-export {
  position: relative;
  z-index: 12;
  margin-left: auto;
}
.score-export summary {
  list-style: none;
  white-space: nowrap;
}
.score-export button {
  white-space: nowrap;
  display: block;
}
.rule-editor {
  display: grid;
  gap: 1rem;
  grid-template-columns: minmax(0, 1fr);
}
.rule {
  display: grid;
  gap: 0.65rem;
  align-items: start;
  grid-template-columns: 1fr 1fr;
}
.rule {
  grid-template-columns: minmax(0, 1fr) minmax(0, 0.9fr) minmax(0, 2fr) auto;
}
.remove {
  grid-column: 4;
  font-size: 1.1em;
}
.values > *:not(span) {
  min-width: 0;
  flex: 1;
  width: 100%;
}
.values input {
  min-height: 2.8rem;
}
.add {
  justify-self: start;
}

.query-bar {
  overflow: visible;
}
.query-bar > button,
.remove,
.clear,
.add {
  border: 0;
  background: transparent;
  cursor: pointer;
  color: var(--color-text);
}
.query-bar > button:hover,
.remove:hover,
.clear:hover,
.add:hover {
  background: rgba(255, 255, 255, 0.06);
}
.query-bar > button.chosen,
.query-bar > button[aria-expanded="true"] {
  color: var(--color-brand);
  background: rgba(var(--theme-rgb), 0.17);
}
.score-export .picker-popup {
  width: max-content;
  top: calc(100% + 8px);
}
.score-export button {
  width: 100%;
  text-align: left;
}
.score-pop {
  position: absolute;
  z-index: 1000;
  width: min(46rem, calc(100vw - 24px));
  padding: 1rem;
  background: var(--color-picker-panel);
  backdrop-filter: blur(24px);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-input);
  box-shadow: var(--shadow-panel);
  overflow: auto;
  scrollbar-width: thin;
  color: var(--color-text);
  font-size: var(--text-sm);
  --row: 40px;
}
.score-pop.sorts {
  width: min(28rem, calc(100vw - 24px));
}
.score-pop.range {
  width: min(22rem, calc(100vw - 24px));
}
.readout {
  text-align: center;
  color: var(--color-brand);
}
.score-pop.range :deep(.picker-popup) {
  margin-top: 0.65rem;
  position: static;
  width: 100%;
  max-height: none;
  padding: 0;
  background: none;
  border: 0;
  box-shadow: none;
}
.score-pop.range :deep(.calendar-grid button) {
  height: 2rem;
  width: 100%;
  aspect-ratio: auto;
}
.score-pop :deep(.inside) {
  background: rgba(var(--theme-rgb), 0.17);
}
.score-pop footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.6rem;
  border-top: 1px solid var(--color-border);
  padding-top: 0.8rem;
  margin-top: 0.8rem;
}
.logic {
  --row: 32px;
}
.logic :deep(.picker-popup) {
  padding-block: 0.25rem;
}
.logic :deep(.picker-option) {
  min-height: var(--row);
  padding-block: 0.25rem;
}
.query-bar .clear {
  border-radius: 999px;
  padding-inline: 1.15em;
  margin: 0;
  background: rgba(var(--theme-rgb), 0.11);
}
.query-bar .clear:hover {
  background: rgba(var(--theme-rgb), 0.19);
}
.score-pop {
  padding-bottom: 0.75rem;
}
.score-pop footer .app-button {
  min-height: calc(var(--control-height) * 0.75);
  min-width: 0;
  padding: calc(var(--space-3) * 0.72) calc(var(--space-6) * 0.72);
}
.score-pop footer .clear {
  margin-right: auto;
}
.add,
.clear {
  color: var(--color-brand);
}
.rule-editor :deep(.picker-trigger),
.values input,
.rule .remove {
  height: var(--row);
  min-height: 0;
  padding: 0 0.55rem;
  gap: 0.25rem;
  box-sizing: border-box;
}
.rule .remove {
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: var(--row);
  padding: 0;
  font-size: 1.35em;
}
.rule-editor :deep(.picker-trigger span) {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.rule-editor :deep(.date-picker > label:empty) {
  display: none;
}
.score-pop:not(.range) :deep(.picker-popup) {
  position: absolute;
  top: 100%;
  left: 0;
  right: auto;
  min-width: 100%;
  width: max-content;
  max-width: calc(100vw - 24px);
  max-height: 240px;
  z-index: 2000;
  color: var(--color-text);
}
.score-pop:not(.range) :deep(.date-picker .picker-popup) {
  width: min(21rem, calc(100vw - 24px));
}
.score-pop :deep(.picker-option) {
  white-space: normal;
  overflow-wrap: anywhere;
}
.sorts .rule {
  grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr) auto;
}
.sorts .remove {
  grid-column: 3;
}
@media (max-width: 760px) {
  .rule {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto;
  }
  .remove {
    grid-column: 3;
    grid-row: 1;
  }
  .values {
    grid-column: 1/-1;
  }
  .values:has(.date-picker) {
    flex-direction: column;
  }
}
</style>
