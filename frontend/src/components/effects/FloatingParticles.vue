<template>
  <div class="fx-particles" aria-hidden="true">
    <span v-for="dot in dots" :key="dot.id" :style="dot.style"></span>
  </div>
</template>

<script setup>
// Self-contained: precompute a fixed set of drifting motes once. Positions are
// randomised at mount (decorative only — no determinism needed).
const PALETTE = ["rgba(110,243,211,", "rgba(94,215,255,", "rgba(255,207,103,"];
const dots = Array.from({ length: 26 }, (_, i) => {
  const size = 2 + Math.random() * 3;
  return {
    id: i,
    style: {
      left: `${Math.random() * 100}%`,
      top: `${Math.random() * 100}%`,
      width: `${size}px`,
      height: `${size}px`,
      color: `${PALETTE[i % PALETTE.length]}0.6)`,
      background: `${PALETTE[i % PALETTE.length]}0.55)`,
      animationDuration: `${8 + Math.random() * 10}s`,
      animationDelay: `${-Math.random() * 12}s`,
    },
  };
});
</script>

<style scoped>
.fx-particles { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
.fx-particles span {
  position: absolute;
  border-radius: 50%;
  box-shadow: 0 0 6px currentColor;
  animation-name: fx-drift;
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}
@keyframes fx-drift {
  0% { transform: translateY(0) scale(1); opacity: 0; }
  12% { opacity: 0.85; }
  88% { opacity: 0.85; }
  100% { transform: translateY(-46px) scale(1.25); opacity: 0; }
}
@media (prefers-reduced-motion: reduce) { .fx-particles span { animation: none; opacity: 0.35; } }
</style>
