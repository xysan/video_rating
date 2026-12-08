<script setup>
import GlassPanel from "../ui/GlassPanel.vue";
defineProps({ labelledby: { type: String, required: true } });
</script>
<template>
  <section class="dashboard-section" :aria-labelledby="labelledby">
    <header class="section-heading"><slot name="heading" /></header>
    <GlassPanel class="dashboard-card-panel"><slot /></GlassPanel>
  </section>
</template>
