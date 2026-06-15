<template>
  <Transition name="lightbox-fade" appear>
    <div class="lightbox" @click.self="$emit('close')">
      <button class="lightbox__close" type="button" aria-label="关闭大图" @click="$emit('close')">×</button>
      <figure class="lightbox__fig">
        <img class="lightbox__img" :src="src" :alt="alt" />
        <figcaption v-if="alt" class="lightbox__cap">{{ alt }}</figcaption>
      </figure>
    </div>
  </Transition>
</template>

<script setup>
import { onBeforeUnmount, onMounted } from "vue";

defineProps({
  src: { type: String, required: true },
  alt: { type: String, default: "" },
});
const emit = defineEmits(["close"]);

function onKey(e) {
  if (e.key === "Escape") emit("close");
}
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>

<style scoped>
.lightbox {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 6vh 6vw;
  background: rgba(4, 8, 12, 0.82);
  backdrop-filter: blur(6px);
}
.lightbox__fig {
  margin: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  max-width: 92vw;
  max-height: 88vh;
}
.lightbox__img {
  max-width: 92vw;
  max-height: 80vh;
  object-fit: contain;
  border-radius: 14px;
  border: 1px solid rgba(157, 214, 255, 0.18);
  box-shadow: 0 30px 90px rgba(0, 0, 0, 0.6);
}
.lightbox__cap {
  color: #e8f5ff;
  font-size: 14px;
  letter-spacing: 0.04em;
  text-align: center;
}
.lightbox__close {
  position: fixed;
  top: 20px;
  right: 24px;
  width: 42px;
  height: 42px;
  border-radius: 999px;
  border: 1px solid rgba(157, 214, 255, 0.3);
  background: rgba(8, 17, 24, 0.9);
  color: #e8f5ff;
  font-size: 26px;
  line-height: 1;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.18s ease, color 0.18s ease, border-color 0.18s ease;
}
.lightbox__close:hover { background: var(--teal); color: #07131a; border-color: var(--teal); }

.lightbox-fade-enter-active, .lightbox-fade-leave-active { transition: opacity 0.2s ease; }
.lightbox-fade-enter-from, .lightbox-fade-leave-to { opacity: 0; }
@media (prefers-reduced-motion: reduce) {
  .lightbox-fade-enter-active, .lightbox-fade-leave-active { transition: none; }
}
</style>
