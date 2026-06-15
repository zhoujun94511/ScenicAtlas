<template>
  <div class="map-ambience" aria-hidden="true">
    <TechGrid v-if="grid" />
    <ProvinceGlow v-if="glow" />
    <RadarSweep v-if="radar" />
    <PulseRings v-if="rings" />
    <FloatingParticles v-if="particles" />
    <CornerHud v-if="hud" />
  </div>
</template>

<script setup>
// Loosely-coupled background ambience: each effect is a standalone component
// with no external deps; this container just composes them and lets each be
// toggled independently via props. Sits behind the (transparent) Leaflet canvas
// so it only fills the empty area, never covering the satellite/province.
import TechGrid from "./effects/TechGrid.vue";
import ProvinceGlow from "./effects/ProvinceGlow.vue";
import RadarSweep from "./effects/RadarSweep.vue";
import PulseRings from "./effects/PulseRings.vue";
import FloatingParticles from "./effects/FloatingParticles.vue";
import CornerHud from "./effects/CornerHud.vue";

defineProps({
  radar: { type: Boolean, default: true },
  rings: { type: Boolean, default: true },
  grid: { type: Boolean, default: true },
  glow: { type: Boolean, default: true },
  particles: { type: Boolean, default: true },
  hud: { type: Boolean, default: true },
});
</script>

<style scoped>
.map-ambience {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
  /* Kept as a gentle backdrop; further dimmed in plain mode (see styles.css)
     where the transparent vector map would otherwise let it compete. */
  opacity: 0.7;
}
</style>
