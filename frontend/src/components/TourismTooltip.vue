<template>
  <div class="tooltip" :class="{ show: tooltip.show }" :style="{ left: `${tooltip.x}px`, top: `${tooltip.y}px` }">
    <div class="t1">{{ tooltip.title }}</div>
    <div class="t2" v-html="tooltip.body"></div>
  </div>
</template>

<script setup>
defineProps({
  tooltip: { type: Object, required: true },
})
</script>
