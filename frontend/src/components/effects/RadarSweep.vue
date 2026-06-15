<template><div class="fx-radar" aria-hidden="true"></div></template>

<style scoped>
/* Slow conic sweep, like a radar. GPU-composited rotate, no layout cost. */
.fx-radar {
  position: absolute;
  left: 50%;
  top: 47%;
  /* Responsive: a fraction of the map container, not a hardcoded pixel size. */
  width: min(88%, 88vh);
  aspect-ratio: 1 / 1;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  pointer-events: none;
  opacity: 0.28;
  background: conic-gradient(from 0deg, rgba(110, 243, 211, 0.13), rgba(110, 243, 211, 0) 30%);
  -webkit-mask-image: radial-gradient(circle, rgba(0, 0, 0, 1) 58%, transparent 72%);
  mask-image: radial-gradient(circle, rgba(0, 0, 0, 1) 58%, transparent 72%);
  animation: fx-radar-spin 10s linear infinite;
}
@keyframes fx-radar-spin { to { transform: translate(-50%, -50%) rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .fx-radar { animation: none; opacity: 0.18; } }
</style>
