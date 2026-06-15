import { computed, onBeforeUnmount, ref, watch } from "vue";

/**
 * Minimal fixed-height virtual list (DOM windowing) — no dependency.
 * Renders only the rows visible in `scrollElRef` (plus an overscan margin), so a
 * list of hundreds of cards stays at a few dozen DOM nodes.
 *
 * The scroll container is often rendered behind a v-if (e.g. only when a search
 * has results), so we attach to it reactively when the element appears rather
 * than in onMounted (when the ref may still be null).
 *
 * @param {import('vue').Ref<HTMLElement|null>} scrollElRef
 * @param {{ itemCount: import('vue').Ref<number>|(() => number), itemHeight: number, overscan?: number }} opts
 */
export function useVirtualList(scrollElRef, { itemCount, itemHeight, overscan = 6 }) {
  const scrollTop = ref(0);
  const viewportH = ref(0);

  const count = computed(() => (typeof itemCount === "function" ? itemCount() : itemCount.value));
  const totalHeight = computed(() => count.value * itemHeight);

  const start = computed(() => Math.max(0, Math.floor(scrollTop.value / itemHeight) - overscan));
  const end = computed(() => {
    const visible = Math.ceil((viewportH.value || 0) / itemHeight);
    return Math.min(count.value, start.value + visible + overscan * 2);
  });
  const offsetY = computed(() => start.value * itemHeight);

  let attachedEl = null;
  let resizeObserver = null;

  function onScroll() {
    if (attachedEl) scrollTop.value = attachedEl.scrollTop;
  }

  function measure() {
    if (attachedEl) viewportH.value = attachedEl.clientHeight;
  }

  function attach(el) {
    if (el === attachedEl) return;
    if (attachedEl) {
      attachedEl.removeEventListener("scroll", onScroll);
      if (resizeObserver) resizeObserver.unobserve(attachedEl);
    }
    attachedEl = el;
    if (el) {
      el.addEventListener("scroll", onScroll, { passive: true });
      measure();
      if (typeof ResizeObserver !== "undefined") {
        if (!resizeObserver) resizeObserver = new ResizeObserver(measure);
        resizeObserver.observe(el);
      }
    }
  }

  // Reattach whenever the (conditionally-rendered) element appears or changes.
  watch(scrollElRef, (el) => attach(el || null), { immediate: true, flush: "post" });

  // Reset to top whenever the underlying list changes (new search).
  watch(count, () => {
    measure();
    if (attachedEl && attachedEl.scrollTop !== 0) attachedEl.scrollTop = 0;
    scrollTop.value = 0;
  });

  // Scroll a given row index into view (used by keyboard navigation).
  function scrollToIndex(index) {
    const el = attachedEl;
    if (!el || index < 0) return;
    const top = index * itemHeight;
    const bottom = top + itemHeight;
    if (top < el.scrollTop) el.scrollTop = top;
    else if (bottom > el.scrollTop + el.clientHeight) el.scrollTop = bottom - el.clientHeight;
  }

  onBeforeUnmount(() => {
    if (attachedEl) attachedEl.removeEventListener("scroll", onScroll);
    if (resizeObserver) resizeObserver.disconnect();
  });

  return { start, end, offsetY, totalHeight, scrollToIndex, measure };
}
