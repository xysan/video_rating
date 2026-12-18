<script setup>
import { ref, onMounted, onBeforeUnmount } from "vue";
import { PhPalette, PhCheck } from "@phosphor-icons/vue";
import { themes, currentTheme, applyTheme } from "../../theme";
const trigger = ref(null),
  menu = ref(null),
  opened = ref(false),
  position = ref({});
function align() {
  if (!opened.value) return;
  const box = trigger.value.getBoundingClientRect();
  position.value = {
    top: box.bottom + 10 + "px",
    right: Math.max(10, window.innerWidth - box.right) + "px",
    maxHeight: Math.max(0, window.innerHeight - box.bottom - 22) + "px",
  };
}
function toggle() {
  opened.value = !opened.value;
  align();
}
function close() {
  opened.value = false;
  trigger.value?.focus({ preventScroll: true });
}
function outside(e) {
  if (!trigger.value?.contains(e.target) && !menu.value?.contains(e.target))
    opened.value = false;
}
function escape(e) {
  if (opened.value && e.key === "Escape") close();
}
onMounted(() => {
  document.addEventListener("pointerdown", outside);
  document.addEventListener("focusin", outside);
  document.addEventListener("keydown", escape);
  window.addEventListener("resize", align);
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", outside);
  document.removeEventListener("focusin", outside);
  document.removeEventListener("keydown", escape);
  window.removeEventListener("resize", align);
});
</script>
<template>
  <div class="theme-tools">
    <button
      ref="trigger"
      class="theme-trigger"
      type="button"
      title="切换主题色"
      aria-label="切换主题色"
      :aria-expanded="opened"
      @click="toggle"
      @keydown.down.prevent="
        opened = true;
        align();
        $nextTick(() => menu?.querySelector('button')?.focus());
      "
    >
      <PhPalette weight="duotone" />
    </button>
    <span class="workspace-badge">NESTLEHOUSE · TEAM</span>
  </div>
  <Teleport to="body">
    <Transition name="palette">
      <section
        v-if="opened"
        ref="menu"
        class="theme-list"
        :style="position"
        aria-label="主题色"
      >
        <strong>主题色</strong>
        <button
          v-for="theme in themes"
          :key="theme.id"
          type="button"
          :aria-pressed="currentTheme === theme.id"
          @click="
            applyTheme(theme.id);
            close();
          "
        >
          <span
            class="swatch"
            :style="{
              background:
                'linear-gradient(135deg,rgb(' +
                theme.rgb +
                '),' +
                theme.glows[0] +
                ')',
            }"
          ></span>
          {{ theme.name
          }}<PhCheck v-if="currentTheme === theme.id" weight="bold" />
        </button>
      </section>
    </Transition>
  </Teleport>
</template>
