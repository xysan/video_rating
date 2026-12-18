<script setup>
import { parseScoreDate } from "./scoreDate";
import {
  nextTick,
  watch,
  useId,
  ref,
  computed,
  onMounted,
  onBeforeUnmount,
} from "vue";
import {
  PhCaretDown,
  PhCalendarBlank,
  PhCaretLeft,
  PhCaretRight,
} from "@phosphor-icons/vue";
const props = defineProps({
  modelValue: String,
  label: String,
  id: String,
  options: Array,
  date: Boolean,
  range: Array,
  floating: Boolean,
  searchable: Boolean,
  allowCustom: Boolean,
  min: String,
  max: String,
});
const emit = defineEmits(["update:modelValue", "update:range"]);
const root = ref(null),
  trigger = ref(null),
  open = ref(false),
  month = ref(new Date(new Date().getFullYear(), new Date().getMonth(), 1));

const search = ref(""),
  searchBox = ref(null),
  active = ref(-1),
  listId = useId();
const matches = computed(() => {
  const term = search.value.trim().toLowerCase();
  return (props.options || []).filter((o) =>
    o.label.toLowerCase().includes(term),
  );
});
const custom = computed(
  () =>
    props.allowCustom &&
    search.value.trim() &&
    !matches.value.some((o) => o.label === search.value.trim()),
);
function move(step) {
  const n = matches.value.length + Number(!!custom.value);
  if (!n) return;
  active.value =
    active.value < 0 ? (step > 0 ? 0 : n - 1) : (active.value + step + n) % n;
  nextTick(() =>
    document
      .getElementById(listId + "-" + active.value)
      ?.scrollIntoView({ block: "nearest" }),
  );
}
function confirm(e) {
  if (e.isComposing || active.value < 0) return;
  const option = matches.value[active.value];
  if (option) choose(option.value);
  else if (custom.value) choose(search.value.trim());
}
watch(search, () => {
  active.value = -1;
  nextTick(() => {
    if (searchBox.value) searchBox.value.closest(".picker-popup").scrollTop = 0;
    placeMenu();
  });
});
function locate(text) {
  const digits = (parseScoreDate(text) || text)?.trim().replace(/[-/]/g, "");
  if (!/^\d{4,8}$/.test(digits)) return;
  const m = Number(digits.slice(4, 6)) || 1;
  if (m <= 12) month.value = new Date(Number(digits.slice(0, 4)), m - 1, 1);
}
function typeDate(text, index, commit = false) {
  const value = commit ? parseScoreDate(text) || text.trim() : text;
  locate(value);
  if (props.range) {
    const dates = props.range.slice();
    dates[index] = value;
    emit("update:range", dates);
  } else emit("update:modelValue", value);
}
const selectedDays = computed(() =>
  (props.range || [props.modelValue]).map(parseScoreDate),
);
const display = computed(() =>
  props.date
    ? props.modelValue || "选择日期"
    : props.options?.find((x) => x.value === props.modelValue)?.label ||
      (props.searchable && props.modelValue) ||
      "请选择",
);
const days = computed(() => {
  const y = month.value.getFullYear(),
    m = month.value.getMonth(),
    offset = (new Date(y, m, 1).getDay() + 6) % 7;
  return Array.from({ length: 42 }, (_, i) => {
    const d = new Date(y, m, i - offset + 1),
      value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    return {
      value,
      day: d.getDate(),
      current: d.getMonth() === m,
      disabled: !!(
        (props.min && value < props.min) ||
        (props.max && value > props.max)
      ),
    };
  });
});

if (props.range?.[0])
  month.value = new Date(props.range[0].slice(0, 7) + "-01T00:00:00");
function pickDay(value) {
  if (!props.range) return choose(value);
  const [start, end] = selectedDays.value;
  emit("update:range", !start || end ? [value, ""] : [start, value].sort());
}
// Place nested menus in the top layer so a scrollable rules list cannot clip them.
function placeMenu() {
  const menu = root.value?.querySelector(".picker-popup:not([inert])");
  if (!props.floating || !menu || !trigger.value) return;
  const box = (props.date ? root.value : trigger.value).getBoundingClientRect();
  const width = document.documentElement.clientWidth;
  const height = window.innerHeight;
  if (menu.showPopover) {
    if (!menu.matches(":popover-open")) menu.showPopover();
    Object.assign(menu.style, {
      position: "absolute",
      margin: "0",
      right: "auto",
      bottom: "auto",
      minWidth: box.width + "px",
      left: box.left + window.scrollX + "px",
      top: box.bottom + window.scrollY + "px",
    });
  }
  menu.style.transform = "none";
  const rect = menu.getBoundingClientRect();
  const above =
    height - box.bottom < Math.min(menu.scrollHeight, 240) &&
    box.top > height - box.bottom;
  menu.style.maxHeight =
    Math.max(
      0,
      Math.min(
        props.date ? 420 : 240,
        (above ? box.top : height - box.bottom) - 8,
      ),
    ) + "px";
  menu.style.transform =
    "translate(" +
    Math.min(0, width - 10 - rect.right) +
    "px," +
    (above ? -box.height - menu.offsetHeight : 0) +
    "px)";
}
function menuMounted() {
  placeMenu();
  if (props.searchable)
    nextTick(() => searchBox.value?.focus({ preventScroll: true }));
  window.addEventListener("resize", placeMenu);
  window.addEventListener("scroll", placeMenu, true);
}
function menuRemoved() {
  window.removeEventListener("resize", placeMenu);
  window.removeEventListener("scroll", placeMenu, true);
}
function show() {
  open.value = !open.value;
  search.value = "";
  active.value = -1;
  if (open.value && props.date) locate(props.modelValue);
}
function choose(value) {
  emit("update:modelValue", value);
  open.value = false;
  trigger.value?.focus();
}
function shift(n) {
  month.value = new Date(
    month.value.getFullYear(),
    month.value.getMonth() + n,
    1,
  );
}
function outside(e) {
  if (!root.value?.contains(e.target)) open.value = false;
}
function escape() {
  open.value = false;
  trigger.value?.focus();
}
onMounted(() => document.addEventListener("pointerdown", outside));
onBeforeUnmount(() => document.removeEventListener("pointerdown", outside));
</script>
<template>
  <div
    ref="root"
    class="glass-picker"
    :class="{ 'date-picker': date }"
    @keydown.esc.stop="escape"
    @focusout="
      (e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) open = false;
      }
    "
  >
    <label v-if="date && !range" :for="id">{{ label }}</label>
    <div v-if="range || (date && floating)" class="date-entry">
      <template v-for="(_, index) in range || [modelValue]" :key="index">
        <span v-if="index">至</span>
        <input
          :value="range ? range[index] : modelValue"
          placeholder="YYYY-MM-DD"
          :aria-label="range ? (index ? '结束日期' : '开始日期') : '发布日期'"
          @focus="locate($event.target.value)"
          @click="!range && !open && show()"
          @input="typeDate($event.target.value, index)"
          @blur="typeDate($event.target.value, index, true)"
          @keydown.enter.prevent="$event.target.blur()"
        />
      </template>
      <button
        v-if="!range"
        ref="trigger"
        aria-label="打开日历"
        type="button"
        @click="show"
      >
        <PhCalendarBlank />
      </button>
    </div>
    <button
      v-else
      :id="id"
      ref="trigger"
      class="picker-trigger"
      type="button"
      :aria-label="label"
      :aria-expanded="open"
      @click="show"
    >
      <span>{{ display }}</span
      ><PhCalendarBlank v-if="date" /><PhCaretDown v-else />
    </button>
    <Transition name="picker-float" @before-leave="el => el.setAttribute('inert','')">
    <div
      v-if="open || range"
      :popover="floating ? 'manual' : undefined"
      @vue:mounted="floating && menuMounted()"
      @vue:before-unmount="floating && menuRemoved()"
      class="picker-popup"
      @mousemove="active = -1"
      :role="date ? 'dialog' : 'group'"
      :aria-label="label"
    >
      <template v-if="date"
        ><header>
          <button type="button" aria-label="上个月" @click="shift(-1)">
            <PhCaretLeft /></button
          ><strong
            >{{ month.getFullYear() }} 年 {{ month.getMonth() + 1 }} 月</strong
          ><button type="button" aria-label="下个月" @click="shift(1)">
            <PhCaretRight />
          </button>
        </header>
        <div class="calendar-grid">
          <span
            v-for="d in ['一', '二', '三', '四', '五', '六', '日']"
            :key="d"
            class="calendar-week"
            >{{ d }}</span
          ><button
            v-for="d in days"
            :key="d.value"
            type="button"
            :disabled="d.disabled"
            :aria-label="d.value"
            :aria-pressed="selectedDays.includes(d.value)"
            :class="{
              'other-month': !d.current,
              inside:
                range && d.value > selectedDays[0] && d.value < selectedDays[1],
            }"
            @click="pickDay(d.value)"
          >
            {{ d.day }}
          </button>
        </div>
        <button
          v-if="!range"
          class="picker-clear"
          type="button"
          @click="choose('')"
        >
          清除日期
        </button></template
      ><template v-else>
        <div v-if="searchable" class="search-head">
          <input
            ref="searchBox"
            v-model="search"
            role="combobox"
            aria-expanded="true"
            :aria-controls="listId"
            :aria-activedescendant="
              active >= 0 ? listId + '-' + active : undefined
            "
            :placeholder="label === '字段' ? '搜索字段' : '搜索选项'"
            :aria-label="'搜索' + label"
            @keydown.down.prevent="move(1)"
            @keydown.up.prevent="move(-1)"
            @keydown.enter.prevent="confirm"
          />
          <button
            v-if="label === '筛选值' && modelValue"
            type="button"
            aria-label="清空选项"
            @click="choose('')"
          >
            ×
          </button>
        </div>
        <div :id="listId" role="listbox" :aria-label="label">
          <button
            v-for="(option, i) in searchable ? matches : options"
            :id="listId + '-' + i"
            role="option"
            :aria-selected="modelValue === option.value"
            :class="{ cursor: searchable && active === i }"
            :key="option.value"
            class="picker-option"
            type="button"
            :aria-pressed="searchable ? undefined : modelValue === option.value"
            @click="choose(option.value)"
          >
            {{ option.label }}</button
          ><button
            v-if="custom"
            :id="listId + '-' + matches.length"
            role="option"
            class="picker-option"
            :class="{ cursor: active === matches.length }"
            @click="choose(search.trim())"
          >
            使用「{{ search.trim() }}」
          </button>
          <div
            v-if="searchable && !matches.length && !custom"
            class="empty-match"
          >
            {{ label === "字段" ? "无匹配字段" : "无匹配选项" }}
          </div>
        </div></template
      >
    </div>
    </Transition>
  </div>
</template>

<style scoped>
.date-entry,
.search-head {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  color: var(--color-muted);
}
.date-entry input,
.search-head input {
  min-width: 0;
  width: 100%;
  height: var(--row, 40px);
  padding: 0 0.5rem;
  border-radius: var(--radius-small);
  background: var(--color-input);
  border: 1px solid var(--color-border);
  font: inherit;
  color: var(--color-text);
  box-sizing: border-box;
}
.date-entry input:focus,
.search-head input:focus {
  outline: 1px solid var(--color-brand);
}
.date-entry button {
  border: 0;
  background: transparent;
  color: var(--color-brand);
  padding: 0;
  display: grid;
  place-items: center;
  cursor: pointer;
}
.search-head {
  position: sticky;
  top: -0.6rem;
  z-index: 1;
  background: var(--color-picker-panel);
  backdrop-filter: blur(20px);
  padding: 0.35rem 0;
  min-width: 10rem;
}
.search-head input {
  border: 0;
}
.empty-match {
  padding: 0.8rem;
  color: var(--color-muted);
}
.picker-popup .cursor:not([aria-pressed="true"]) {
  background: var(--theme-soft);
  color: var(--color-brand);
}
.search-head ~ div button {
  scroll-margin-top: 3.6rem;
}
</style>
