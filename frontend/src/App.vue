<template>
  <div class="app-shell">
    <div class="ambient ambient-a"></div>
    <div class="ambient ambient-b"></div>
    <div class="ambient ambient-c"></div>

    <div class="loading" v-if="loading && !payload">
      <div class="loading-card">
        <div class="loading-title">正在加载文旅地图</div>
        <div class="loading-sub">Loading...</div>
      </div>
    </div>

    <div class="error-card" v-if="error">
      <div class="error-card__panel">
        <div class="error-title">加载失败</div>
        <div class="error-sub">{{ error }}</div>
        <button class="retry-btn" @click="reload">重新加载</button>
      </div>
    </div>

    <div v-else class="dashboard">
      <TourismSidebar
        :payload="payload"
        :state="state"
        :level-options="levelOptions"
        :visible-cities="visibleCities"
        :search-summary="searchSummary"
        :search-loading="searchState.loading"
        :search-cities="searchCities"
        :search-scenic="searchScenic"
        :search-mode="searchMode"
        :search-updated-at="searchState.updatedAt"
        @set-level="setLevel"
        @reset-filters="resetFilters"
        @focus-top-city="focusTopCity"
        @toggle-city="toggleCity"
        @hover-city="hoverCity"
        @hover-record="hoverRecord"
        @select-record="selectRecord"
        @leave-hover="leaveHover"
        @view-image="openLightbox"
      />

      <TourismMap
        :payload="payload"
        :state="state"
        :visible-cities="visibleCities"
        :visible-featured="visibleFeatured"
        :emphasis-city="emphasisCity"
        :active-city="activeCity"
        :footer-text="footerText"
        :map-focus="mapFocus"
        @toggle-city="toggleCity"
        @select-record="selectRecord"
        @reset-view="resetMapView"
      />

      <TourismDetail
        :active-record="activeRecord"
        :detail-tags="detailTags"
        :detail-summary="detailSummary"
        :detail-facts="detailFacts"
        :detail-stats="detailStats"
        :detail-city-top="detailCityTop"
        :selected-id="state.selectedId"
        @select-record="selectRecord"
        @view-image="openLightbox"
      />
    </div>

    <TourismTooltip :tooltip="tooltip" />
    <TourismLightbox v-if="lightbox" :src="lightbox.src" :alt="lightbox.alt" @close="lightbox = null" />
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import TourismDetail from "./components/TourismDetail.vue";
import TourismLightbox from "./components/TourismLightbox.vue";
import TourismMap from "./components/TourismMap.vue";
import TourismSidebar from "./components/TourismSidebar.vue";
import TourismTooltip from "./components/TourismTooltip.vue";
import { levelOptions, useTourismDashboard } from "./composables/useTourismDashboard";

const {
  payload,
  state,
  searchState,
  tooltip,
  activeRecord,
  activeCity,
  searchCities,
  searchScenic,
  searchMode,
  searchSummary,
  detailTags,
  detailSummary,
  detailFacts,
  detailStats,
  detailCityTop,
  visibleCities,
  visibleFeatured,
  emphasisCity,
  mapFocus,
  footerText,
  load,
  resetMapView,
  setLevel,
  resetFilters,
  focusTopCity,
  toggleCity,
  selectRecord,
  hoverCity,
  hoverRecord,
  leaveHover,
} = useTourismDashboard();

const loading = ref(false);
const error = ref("");

// Full-image lightbox: { src, alt } when open, null when closed.
const lightbox = ref(null);
function openLightbox(payload) {
  if (payload?.src) lightbox.value = { src: payload.src, alt: payload.alt || "" };
}

async function reload() {
  loading.value = true;
  error.value = "";
  try {
    await load();
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  await reload();
});
</script>
