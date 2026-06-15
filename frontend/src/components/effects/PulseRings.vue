<template>
  <div class="fx-rings" aria-hidden="true">
    <span></span><span></span><span></span>
  </div>
</template>

<style scoped>
/* Concentric rings expanding outward from the centre — a calm "breathing". */
.fx-rings {
  position: absolute;
  left: 50%;
  top: 47%;
  transform: translate(-50%, -50%);
  pointer-events: none;
}
.fx-rings span {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 24vh;
  height: 24vh;
  margin: -12vh 0 0 -12vh;
  border: 1px solid rgba(110, 243, 211, 0.18);
  border-radius: 50%;
  opacity: 0;
  animation: fx-ring-pulse 6s ease-out infinite;
}
.fx-rings span:nth-child(2) { animation-delay: 2s; }
.fx-rings span:nth-child(3) { animation-delay: 4s; }
@keyframes fx-ring-pulse {
  0% { transform: scale(0.3); opacity: 0.5; }
  80% { opacity: 0.06; }
  100% { transform: scale(3); opacity: 0; }
}
@media (prefers-reduced-motion: reduce) { .fx-rings span { animation: none; opacity: 0.12; } }
</style>
