<template>
  <aside class="panel side">
    <dv-border-box-13
      class="panel-frame"
      :color="['rgba(110, 243, 211, 0.4)', 'rgba(94, 215, 255, 0.22)']"
      background-color="transparent"
    />
    <div class="side-header">
      <img class="brand-logo" :src="logoUrl" width="48" height="48" alt="河南文旅景区图集 品牌标识" />
      <div class="eyebrow">I LOVE HE NAN</div>
      <div class="title">河南旅游景区集</div>
      <dv-decoration-2 class="header-deco" :color="['rgba(110, 243, 211, 0.55)', 'rgba(94, 215, 255, 0.3)']" />
    </div>

    <div class="metrics">
      <div class="metric">
        <div class="label">景区总量</div>
        <div class="value"><dv-digital-flop :config="totalFlop" class="metric-flop" /></div>
      </div>
      <div class="metric">
        <div class="label">城市数量</div>
        <div class="value"><dv-digital-flop :config="cityFlop" class="metric-flop" /></div>
      </div>
      <div class="metric">
        <div class="label">5A 景区</div>
        <div class="value"><dv-digital-flop :config="fiveAFlop" class="metric-flop" /></div>
      </div>
      <div class="metric">
        <div class="label">平均评分</div>
        <div class="value"><dv-digital-flop :config="scoreFlop" class="metric-flop" /><span class="unit">分</span></div>
      </div>
    </div>

    <div class="section" ref="sectionEl">
      <h3>筛选</h3>
      <div class="chips">
        <button
          v-for="level in levelOptions"
          :key="level"
          class="chip"
          :class="{ active: state.level === level }"
          @click="$emit('set-level', level)"
        >
          {{ level === "ALL" ? "全部等级" : level }}
        </button>
      </div>

      <input
        v-model="state.query"
        class="search"
        placeholder="搜索景区、城市、标签..."
        @keydown.down.prevent="moveSelection(1)"
        @keydown.up.prevent="moveSelection(-1)"
        @keydown.enter.prevent="activateSelection"
        @keydown.esc.prevent="clearSelection"
      />
      <div class="search-hint">
        <span class="dot" :class="{ loading: searchLoading }"></span>
        <span>{{ searchSummary }}</span>
      </div>

      <div class="chips chips-actions">
        <button class="chip ghost" @click="$emit('reset-filters')">清除筛选</button>
        <button class="chip ghost" @click="$emit('focus-top-city')">最热城市</button>
      </div>

      <transition-group name="search-zoom" tag="div" class="search-results" v-if="searchLoading || searchCities.length || searchScenic.length">
        <div :key="`head-${searchUpdatedAt}`">
          <div class="results-head">
            <h3>全局搜索结果</h3>
            <span>{{ searchCities.length }} 城市 / {{ searchScenic.length }} 景区</span>
          </div>
        </div>

        <div class="result-group" v-if="searchCities.length" :key="`cities-${searchUpdatedAt}`" :style="{ order: scenicFirst ? 2 : 1 }">
          <div class="result-group-title">城市 <span class="result-count">{{ searchCities.length }}</span></div>
          <div
            v-for="(city, index) in searchCities"
            :key="city.name"
            class="card compact result-card"
            :class="{ active: state.cityId === city.id, 'is-selected': state.cityId === city.id, selected: currentSelection.kind === 'city' && currentSelection.index === index }"
            :style="{ '--stagger': `${index * 60}ms` }"
            @click="$emit('toggle-city', city)"
            @mouseenter="$emit('hover-city', city, $event)"
            @mouseleave="$emit('leave-hover')"
          >
            <div class="topline">
              <div class="name" v-html="highlight(city.label)"></div>
              <div class="pill">{{ city.visibleCount ?? city.count }}</div>
            </div>
            <div class="meta">
              <span>平均 {{ (city.avgScore || 0).toFixed(1) }} 分</span>
              <span>联动 {{ city.visibleCount ?? city.count }} 处</span>
            </div>
          </div>
        </div>

        <div class="result-group" v-if="searchScenic.length" :key="`scenic-${searchUpdatedAt}`" :style="{ order: scenicFirst ? 1 : 2 }">
          <div class="result-group-title">景区 <span class="result-count">{{ searchScenic.length }}</span></div>
          <!-- Virtualised: render only the visible window of (possibly hundreds of) matches. -->
          <div ref="scenicScrollEl" class="vlist">
            <div class="vlist-spacer" :style="{ height: `${scenicTotalHeight}px` }">
              <div class="vlist-window" :style="{ transform: `translateY(${scenicOffsetY}px)` }">
                <div
                  v-for="(item, index) in scenicWindow"
                  :key="item.id"
                  class="card compact scenic-result result-card vrow"
                  :class="{ active: state.selectedId === item.id, 'is-selected': state.selectedId === item.id, selected: currentSelection.kind === 'scenic' && currentSelection.index === scenicStart + index }"
                  @click="$emit('select-record', item)"
                  @mouseenter="$emit('hover-record', item, $event)"
                  @mouseleave="$emit('leave-hover')"
                >
                  <img
                    v-if="item.image"
                    class="card-thumb zoomable"
                    :src="item.image"
                    :alt="item.name"
                    loading="lazy"
                    @click.stop="$emit('view-image', { src: item.image, alt: item.name })"
                  />
                  <div class="card-main">
                    <div class="topline">
                      <div class="name" v-html="highlight(item.name)"></div>
                      <div class="pill">{{ item.score }} 分</div>
                    </div>
                    <div class="meta">
                      <span v-html="highlight(item.city)"></span>
                      <span v-html="highlight(`${item.level} / ${item.category || '文旅景点'}`)"></span>
                    </div>
                    <div class="summary" v-html="highlight(item.summary || '暂无简介')"></div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </transition-group>

      <template v-if="showHotCities">
        <h3>热门城市</h3>
        <div class="list">
          <div
            v-for="(city, index) in visibleCities"
            :key="city.name"
            class="card"
            :class="{ active: state.cityId === city.id, 'is-selected': state.cityId === city.id }"
            @click="$emit('toggle-city', city)"
            @mouseenter="$emit('hover-city', city, $event)"
            @mouseleave="$emit('leave-hover')"
          >
            <div class="topline">
              <div class="name">{{ city.label }}</div>
              <div class="pill">#{{ index + 1 }} {{ city.visibleCount }}/{{ city.count }}</div>
            </div>
            <div class="meta">
              <span>平均 {{ city.avgScore.toFixed(1) }} 分</span>
              <span>{{ city.count }} 处景区</span>
            </div>
            <div class="bar">
              <span :style="{ width: `${Math.max(18, Math.min(100, (city.visibleCount / Math.max(1, city.count)) * 100))}%` }"></span>
            </div>
          </div>
        </div>
      </template>
    </div>
  </aside>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";
import logoUrl from "../assets/logo.svg";
import { useVirtualList } from "../composables/useVirtualList";

// DataV digital-flop configs for the four metrics (animated odometer numbers).
const FLOP_STYLE = { fill: "#e8f5ff", fontSize: 26, fontWeight: "bold" };
const flop = (value, extra = {}) => ({ number: [value], content: "{nt}", textAlign: "left", style: FLOP_STYLE, ...extra });
const totalFlop = computed(() => flop(props.payload?.stats?.total || 0));
const cityFlop = computed(() => flop(props.payload?.stats?.cityCount || 0));
const fiveAFlop = computed(() => flop(props.payload?.stats?.levelCounts?.["5A"] || 0));
const scoreFlop = computed(() => flop(props.payload?.stats?.avgScore || 0, { toFixed: 1 }));

// Fixed row height for a virtualised scenic card (card height + 10px gap).
const SCENIC_ROW_H = 96;

const props = defineProps({
  payload: { type: Object, default: null },
  state: { type: Object, required: true },
  levelOptions: { type: Array, required: true },
  visibleCities: { type: Array, required: true },
  searchSummary: { type: String, required: true },
  searchLoading: { type: Boolean, required: true },
  searchCities: { type: Array, required: true },
  searchScenic: { type: Array, required: true },
  searchMode: { type: String, default: "none" },
  searchUpdatedAt: { type: Number, required: true },
})

const emit = defineEmits([
  "set-level",
  "reset-filters",
  "focus-top-city",
  "toggle-city",
  "hover-city",
  "hover-record",
  "select-record",
  "leave-hover",
  "view-image",
])

// Virtualised scenic results (now uncapped — could be hundreds of matches).
const scenicScrollEl = ref(null);
const {
  start: scenicStart,
  end: scenicEnd,
  offsetY: scenicOffsetY,
  totalHeight: scenicTotalHeight,
  scrollToIndex: scenicScrollToIndex,
} = useVirtualList(scenicScrollEl, {
  itemCount: () => props.searchScenic.length,
  itemHeight: SCENIC_ROW_H,
});
const scenicWindow = computed(() => props.searchScenic.slice(scenicStart.value, scenicEnd.value));

const selection = ref({ kind: "city", index: -1 });

// Keep the keyboard-selected scenic row visible inside the virtual window.
watch(
  () => (selection.value.kind === "scenic" ? selection.value.index : -1),
  (idx) => {
    if (idx >= 0) scenicScrollToIndex(idx);
  },
);

const sectionEl = ref(null);
// Follow the selected city: when a city is selected (list/map/search) scroll its
// card into view (centered) without yanking the list to the top. When selection
// is cleared (重置视角/deselect → cityId null) there's no card to follow, so the
// list returns to the top — consistent with the detail panel's full reset.
watch(
  () => props.state.cityId,
  async () => {
    await nextTick();
    if (!sectionEl.value) return;
    const active = sectionEl.value.querySelector(".list .card.active");
    // Selected city → follow (center it); cleared (重置视角/deselect) → back to top.
    if (active) active.scrollIntoView({ block: "center" });
    else sectionEl.value.scrollTop = 0;
  },
);

const hasQuery = computed(() => Boolean(props.state?.query?.trim()));
const hasLevelFilter = computed(() => Boolean(props.state?.level && props.state.level !== "ALL"));
// Hide 热门城市 only in a pure level-filter state that has results — those cities
// already appear in the global-search 城市 group above, so repeating them at the
// bottom is noise. Default (no filter) and text-search states still show it.
const showHotCities = computed(
  () => !(hasLevelFilter.value && !hasQuery.value && props.visibleCities.length > 0),
);

const currentSelection = computed(() => selection.value);
// When scenic is the dominant result (e.g. a 5A level filter), surface the
// 景区 group above 城市 so the image cards aren't buried mid-panel.
const scenicFirst = computed(() => preferredKind.value === "scenic");
const preferredKind = computed(() => {
  if (props.searchMode === "city") return "city";
  if (props.searchMode === "scenic") return "scenic";
  if (props.searchMode === "mixed") return props.searchCities.length ? "city" : "scenic";
  return props.searchScenic.length ? "scenic" : "city";
});

watch(
  () => [props.state.query, props.searchUpdatedAt, props.searchMode],
  () => {
    selection.value = preferredKind.value === "city"
      ? (props.searchCities.length ? { kind: "city", index: 0 } : props.searchScenic.length ? { kind: "scenic", index: 0 } : { kind: "city", index: -1 })
      : (props.searchScenic.length ? { kind: "scenic", index: 0 } : props.searchCities.length ? { kind: "city", index: 0 } : { kind: "city", index: -1 });
  },
  { immediate: true },
);

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function highlight(text) {
  const query = String(props.state?.query || "").trim();
  const safe = escapeHtml(text);
  if (!query) return safe;
  const tokens = query.split(/\s+/).filter(Boolean);
  if (!tokens.length) return safe;
  const pattern = new RegExp(`(${tokens.map((token) => token.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return safe.replace(pattern, '<span class="match">$1</span>');
}

function moveSelection(step) {
  const cityCount = props.searchCities.length;
  const scenicCount = props.searchScenic.length;
  const total = cityCount + scenicCount;
  if (!total) return;

  const baseKind = preferredKind.value === "city" && cityCount ? "city" : preferredKind.value === "scenic" && scenicCount ? "scenic" : selection.value.kind === "city" ? "city" : "scenic";
  let flatIndex = selection.value.index;
  if (flatIndex < 0) flatIndex = 0;
  if (baseKind === "scenic") flatIndex += cityCount;

  flatIndex = (flatIndex + step + total) % total;
  if (flatIndex < cityCount) {
    selection.value = { kind: "city", index: flatIndex };
    return;
  }
  selection.value = { kind: "scenic", index: flatIndex - cityCount };
}

function activateSelection() {
  if (selection.value.kind === "city") {
    const item = props.searchCities[selection.value.index];
    if (item) emit("toggle-city", item);
    return;
  }
  const item = props.searchScenic[selection.value.index];
  if (item) emit("select-record", item);
}

function clearSelection() {
  selection.value = preferredKind.value === "city"
    ? (props.searchCities.length ? { kind: "city", index: 0 } : props.searchScenic.length ? { kind: "scenic", index: 0 } : { kind: "city", index: -1 })
    : (props.searchScenic.length ? { kind: "scenic", index: 0 } : props.searchCities.length ? { kind: "city", index: 0 } : { kind: "city", index: -1 });
}
</script>



