<script setup>
const currentYear = new Date().getFullYear();
const copyrightYears = currentYear > 2026 ? `2026-${currentYear}` : "2026";
</script>

<template>
  <footer class="site-footer">
    <span>Copyright © {{ copyrightYears }} 成都雀立盛熙文化传媒有限公司 版权所有</span>
    <a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">互联网ICP备案：蜀ICP备2026053073号-1</a>
  </footer>
</template>

<style scoped>
.site-footer {
  flex: none;
  text-align: center;
  color: var(--color-muted);
  font-size: var(--text-xs);
  line-height: 1.5;
}
.site-footer a {
  display: inline-block;
  margin-inline: 2em .6em;
  white-space: nowrap;
  text-decoration: none;

}
.site-footer a:hover,
.site-footer a:focus-visible {
  color: var(--color-brand);
}
</style>