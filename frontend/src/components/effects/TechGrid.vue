<template><div class="fx-grid" aria-hidden="true"></div></template>

<style scoped>
/* Faint tech grid, masked to fade out toward the edges so it never competes
   with the map content. Static (no animation) — cheapest possible. */
.fx-grid {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image:
    linear-gradient(rgba(110, 243, 211, 0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(110, 243, 211, 0.05) 1px, transparent 1px);
  background-size: 46px 46px;
  -webkit-mask-image: radial-gradient(circle at 50% 46%, rgba(0, 0, 0, 0.85), transparent 72%);
  mask-image: radial-gradient(circle at 50% 46%, rgba(0, 0, 0, 0.85), transparent 72%);
}
</style>
