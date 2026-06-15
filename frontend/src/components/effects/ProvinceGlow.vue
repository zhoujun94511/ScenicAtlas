<template><div class="fx-glow" aria-hidden="true"></div></template>

<style scoped>
/* Soft breathing halo behind the province so the map subject "floats". */
.fx-glow {
  position: absolute;
  left: 50%;
  top: 47%;
  width: min(70%, 70vh);
  aspect-ratio: 1 / 1;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  pointer-events: none;
  background: radial-gradient(circle, rgba(94, 215, 255, 0.07), rgba(110, 243, 211, 0.035) 42%, transparent 70%);
  animation: fx-glow-breathe 7s ease-in-out infinite;
}
@keyframes fx-glow-breathe { 0%, 100% { opacity: 0.55; } 50% { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .fx-glow { animation: none; } }
</style>
