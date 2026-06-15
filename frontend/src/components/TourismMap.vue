<template>
  <main class="panel map-panel">
    <dv-border-box-13
      class="panel-frame"
      :color="['rgba(110, 243, 211, 0.4)', 'rgba(94, 215, 255, 0.22)']"
      background-color="transparent"
    />
    <div class="map-top">
      <div>
        <div class="map-title">省域轮廓 · 景区分布 · 城市聚焦</div>
        <div class="map-desc">
          点击城市查看其景区 · 滚轮缩放 · 拖拽漫游
        </div>
      </div>
      <div class="legend">
        <span><i style="background: var(--teal)"></i>城市</span>
        <span><i style="background: #ffcf67"></i>5A</span>
        <span><i style="background: #f5a623"></i>4A</span>
        <span><i style="background: #5ec7ff"></i>3A</span>
        <span><i style="background: #9aa7b3"></i>2A</span>
        <span><i style="background: var(--coral)"></i>选中</span>
      </div>
    </div>

    <div class="map-stage">
      <div class="leaflet-shell" :class="`mode-${mapMode}`">
        <MapAmbience :hud="false" />
        <div class="map-title-float" :class="{ show: Boolean(activeCity) }">
          <div class="map-title-float__eyebrow">当前镜头</div>
          <div class="map-title-float__name">{{ activeCity?.label || activeCity?.name || "全局概览" }}</div>
        <div class="map-title-float__meta">
          <span v-if="activeCity">均分 {{ activeCity.avgScore.toFixed(1) }} 分</span>
          <span v-if="!activeCity">正在等待聚焦目标</span>
        </div>
        </div>

        <div class="map-modes">
          <button type="button" :class="{ active: mapMode === 'rich' }" @click="setMode('rich')">地图模式</button>
          <button type="button" :class="{ active: mapMode === 'plain' }" @click="setMode('plain')">普通模式</button>
        </div>

        <div ref="mapEl" class="leaflet-canvas"></div>
        <button class="map-reset" type="button" @click="$emit('reset-view')">重置视角</button>
      </div>
    </div>

    <div class="map-footer">
      <div class="status"><span class="dot"></span><span>{{ footerText }}</span></div>
      <div class="footer-actions">
        <span>&copy; 2024–2026 All rights reserved.</span>
      </div>
    </div>
  </main>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import MapAmbience from "./MapAmbience.vue";

const props = defineProps({
  payload: { type: Object, default: null },
  state: { type: Object, required: true },
  visibleCities: { type: Array, required: true },
  visibleFeatured: { type: Array, required: true },
  emphasisCity: { type: String, default: null },
  activeCity: { type: Object, default: null },
  footerText: { type: String, required: true },
  mapFocus: { type: Object, default: null },
});

const emit = defineEmits(["toggle-city", "select-record", "reset-view"]);

// Level palette is kept clear of teal (reserved for cities) and coral (reserved
// for the current selection), so every colour on the map maps to one meaning.
const LEVEL_COLORS = { "5A": "#ffcf67", "4A": "#f5a623", "3A": "#5ec7ff", "2A": "#9aa7b3" };
const SELECTED_COLOR = "#ff8e72";
const CITY_COLOR = "#6ef3d3";
// Geographic extent of the satellite PNG (matches the original MAP_GEO_BOUNDS).
// Leaflet bounds are [[south, west], [north, east]].
const DEFAULT_MAP_BOUNDS = [[31.383448, 110.360476], [36.365931, 116.65032]];

const mapEl = ref(null);
const mapMode = ref("rich");

let map = null;
let satelliteLayer = null;
let outlineLayer = null;
let scenicLayer = null;
// A single shared canvas renderer for the (potentially 100+) scenic points.
// Drawing them on one canvas instead of one SVG node each removes the main-thread
// spike that caused a visible stutter when a city's points appear during the
// zoom-in animation. City markers / selected pulse stay on SVG (few nodes, and
// they rely on DOM + CSS for labels and the pulse animation).
let scenicRenderer = null;
let cityLayer = null;
let selectedLayer = null;
let selectedPulseLayer = null;
let capitalStar = null;
let zoomControl = null;
let resizeObserver = null;
const featureByName = new Map();

function getMapBounds() {
  const bounds = props.payload?.bounds;
  if (
    bounds
    && Number.isFinite(bounds.minLng)
    && Number.isFinite(bounds.maxLng)
    && Number.isFinite(bounds.minLat)
    && Number.isFinite(bounds.maxLat)
  ) {
    return [[bounds.minLat, bounds.minLng], [bounds.maxLat, bounds.maxLng]];
  }
  return DEFAULT_MAP_BOUNDS;
}

function getViewBounds() {
  return L.latLngBounds(getMapBounds()).pad(0.12);
}

function levelColor(level) {
  return LEVEL_COLORS[level] || "#9aa7b3";
}

// City bubbles are circleMarkers (fixed pixel radius), so on their own they
// don't track zoom. We size by 景区数量 for a base radius, then scale that by
// the current zoom (clamped) so they shrink to an uncluttered overview and
// grow modestly as you zoom into a city.
function cityRadius(count, zoom) {
  const base = 4 + Math.sqrt(Math.max(0, count)) * 0.5;
  const z = zoom ?? (map ? map.getZoom() : 6.5);
  // Gentle, tightly-clamped zoom response: bubbles stay roughly constant so the
  // selected city's marker never balloons enough to cover its scenic points
  // once the map has zoomed into that city's boundary.
  const factor = Math.min(1.35, Math.max(0.85, Math.pow(1.25, z - 6.5)));
  return base * factor;
}

const CAPITAL_CITY = "郑州市";

// Hide the selected city's ring once the map is zoomed meaningfully past the
// whole-province overview (i.e. you've zoomed into a city), leaving just the
// name label. Computed from the province bounds so it adapts to any viewport
// size — a fixed zoom threshold breaks on large screens where the overview
// itself sits at a high zoom.
function isZoomedIntoCity() {
  if (!map) return false;
  const overviewZoom = map.getBoundsZoom(L.latLngBounds(getMapBounds()));
  return map.getZoom() > overviewZoom + 0.6;
}

function updateCityRadii() {
  if (!cityLayer) return;
  const z = map.getZoom();
  cityLayer.eachLayer((m) => {
    if (typeof m._cityCount === "number") m.setRadius(cityRadius(m._cityCount, z));
    // Show the selected city's ring at overview, hide it once zoomed in.
    if (m._isActive) {
      const hidden = isZoomedIntoCity();
      m.setStyle({ opacity: hidden ? 0 : 1, fillOpacity: hidden ? 0 : 0.12 });
    }
  });
  // Hide the capital ★ together with the selected ring once zoomed into it.
  if (capitalStar && capitalStar._ownerActive) capitalStar.setOpacity(isZoomedIntoCity() ? 0 : 1);
}

function buildScenic() {
  if (scenicLayer) {
    map.removeLayer(scenicLayer);
  }
  scenicLayer = L.layerGroup();
  (props.visibleFeatured || [])
    .filter((r) => Number.isFinite(r.lng) && Number.isFinite(r.lat))
    .forEach((r) => {
      const marker = L.circleMarker([r.lat, r.lng], {
        renderer: scenicRenderer,
        radius: 3.5 + Math.sqrt(Math.max(0, r.score || 0)) * 0.45,
        color: "rgba(7, 17, 24, 0.7)",
        weight: 0.6,
        fillColor: levelColor(r.level),
        fillOpacity: 0.92,
      });
      marker.bindTooltip(
        `<b>${r.name}</b><br/>${r.city} · ${r.level} · ${r.score} 分<br/><span style="color:#90a8b8">${r.category || "文旅景点"}</span>`,
        { direction: "top", offset: [0, -2], sticky: true, className: "leaflet-scenic-tip" },
      );
      marker.on("click", () => emit("select-record", r));
      scenicLayer.addLayer(marker);
    });
  scenicLayer.addTo(map);
}

function buildCities() {
  if (cityLayer) {
    map.removeLayer(cityLayer);
  }
  cityLayer = L.layerGroup();
  (props.visibleCities || [])
    .filter((c) => Number.isFinite(c.lng) && Number.isFinite(c.lat))
    .forEach((c) => {
      const count = c.visibleCount ?? c.count;
      const isCapital = c.name === CAPITAL_CITY;
      // A selected city is highlighted on its own bubble (coral), so "选中城市"
      // reads on the city circle rather than jumping to a scenic point.
      const isActive = props.state.focusKind === "city" && props.activeCity && c.name === props.activeCity.name;
      const ringHidden = isActive && isZoomedIntoCity();
      const marker = L.circleMarker([c.lat, c.lng], {
        radius: cityRadius(count, map.getZoom()),
        color: isActive ? SELECTED_COLOR : (isCapital ? "#ffcf67" : CITY_COLOR),
        weight: isActive ? 3 : (isCapital ? 2.2 : 1.4),
        fillColor: isActive ? SELECTED_COLOR : CITY_COLOR,
        // Selected city = near-hollow coral ring at overview; once zoomed into
        // the city the ring is hidden entirely, leaving just the name label.
        opacity: ringHidden ? 0 : 1,
        fillOpacity: ringHidden ? 0 : (isActive ? 0.12 : 0.32),
        className: isActive ? "city-active" : "",
      });
      marker.bindTooltip(c.label, {
        permanent: true,
        direction: "right",
        offset: [6, 0],
        className: isCapital ? "leaflet-city-label leaflet-city-capital" : "leaflet-city-label",
      });
      marker._cityCount = count;
      marker._isActive = isActive;
      marker.on("click", () => emit("toggle-city", c));
      cityLayer.addLayer(marker);

      // Capital marker: a ★ pinned to the city centre so it sits inside the
      // coral selection ring (not floating beside the name label).
      if (isCapital) {
        capitalStar = L.marker([c.lat, c.lng], {
          icon: L.divIcon({ className: "capital-star", html: "★", iconSize: [16, 16], iconAnchor: [8, 8] }),
          interactive: false,
          keyboard: false,
        });
        capitalStar._ownerActive = isActive;
        if (isActive && isZoomedIntoCity()) capitalStar.setOpacity(0);
        cityLayer.addLayer(capitalStar);
      }
    });
  cityLayer.addTo(map);
}

function buildSelected() {
  if (selectedLayer) {
    map.removeLayer(selectedLayer);
    selectedLayer = null;
  }
  if (selectedPulseLayer) {
    map.removeLayer(selectedPulseLayer);
    selectedPulseLayer = null;
  }
  // The coral pin marks a specific scenic the user picked. When the selection
  // is a city, the city bubble carries the highlight instead (see buildCities),
  // so we don't drop a stray pin on that city's hero scenic.
  if (props.state.focusKind !== "scenic") return;
  const selected = (props.payload?.records || []).find((r) => r.id === props.state.selectedId);
  if (!selected || !Number.isFinite(selected.lng) || !Number.isFinite(selected.lat)) return;
  selectedPulseLayer = L.circleMarker([selected.lat, selected.lng], {
    radius: 26,
    color: SELECTED_COLOR,
    weight: 1,
    fillColor: SELECTED_COLOR,
    fillOpacity: 0,
    opacity: 0.4,
    className: "leaflet-selected-pulse",
  });
  selectedPulseLayer.addTo(map);
  selectedLayer = L.circleMarker([selected.lat, selected.lng], {
    radius: 12,
    color: "#fff",
    weight: 2.6,
    fillColor: SELECTED_COLOR,
    fillOpacity: 0.95,
    className: "leaflet-selected-core",
  });
  selectedLayer.addTo(map);
}

// City lookup + scenic-count range, used to shade each province region by how
// many scenics it has (a choropleth) in plain mode.
let cityByName = new Map();
let countMin = 0;
let countMax = 1;
function buildCityMetrics() {
  cityByName = new Map();
  const counts = [];
  for (const c of props.payload?.cities || []) {
    cityByName.set(c.name, c);
    counts.push(c.count || 0);
  }
  countMin = counts.length ? Math.min(...counts) : 0;
  countMax = counts.length ? Math.max(...counts) : 1;
}
function countRatio(name) {
  const c = cityByName.get(name);
  if (!c) return 0;
  return countMax > countMin ? (c.count - countMin) / (countMax - countMin) : 0.5;
}

function outlineStyle(feature) {
  const name = feature.properties.name;
  const active = props.activeCity && name === props.activeCity.name;
  const plain = mapMode.value === "plain";
  // Selected region = CORAL (matches the selected city bubble); unselected =
  // teal choropleth by scenic count; hover = brighter teal (set on mouseover).
  // Coral-vs-teal keeps "已选" unmistakable from a mere hover.
  let fillColor = active ? "rgba(255, 142, 114, 0.22)" : "rgba(16, 28, 38, 0.55)";
  if (plain) {
    fillColor = active
      ? "rgba(255, 142, 114, 0.34)"
      : `rgba(110, 243, 211, ${(0.08 + countRatio(name) * 0.4).toFixed(3)})`;
  }
  return {
    color: active ? "#ff8e72" : "rgba(110, 243, 211, 0.35)",
    weight: active ? 2.4 : 1,
    fillColor,
    fillOpacity: plain ? 1 : 0,
    className: "province-outline",
  };
}

function refreshOutlineStyle() {
  if (outlineLayer) outlineLayer.setStyle(outlineStyle);
}

function applyMode() {
  if (!map) return;
  if (mapMode.value === "rich") {
    if (satelliteLayer && !map.hasLayer(satelliteLayer)) satelliteLayer.addTo(map);
  } else if (satelliteLayer && map.hasLayer(satelliteLayer)) {
    map.removeLayer(satelliteLayer);
  }
  refreshOutlineStyle();
}

function renderAll() {
  if (!map) return;
  refreshOutlineStyle();
  buildScenic();
  buildCities();
  buildSelected();
}

function setMode(mode) {
  if (mapMode.value === mode) return;
  mapMode.value = mode;
  applyMode();
}

function applyFocus(focus) {
  if (!map || !focus) return;
  // Clicking a city: fit its boundary polygon to the viewport.
  if (focus.cityName && featureByName.has(focus.cityName)) {
    map.flyToBounds(featureByName.get(focus.cityName).getBounds(), {
      duration: 0.6,
      padding: [28, 28],
      maxZoom: 12,
    });
    return;
  }
  if (Number.isFinite(focus.lng) && Number.isFinite(focus.lat)) {
    const currentZoom = map.getZoom();
    const targetZoom = Number.isFinite(focus.zoom) ? focus.zoom : currentZoom;
    // First entry can gently push the camera in; once the user is already in
    // the content, later clicks only pan so the view never feels like it is
    // bouncing back and forth.
    if (focus.preserveZoom || !Number.isFinite(currentZoom) || !Number.isFinite(targetZoom) || targetZoom <= currentZoom) {
      map.panTo([focus.lat, focus.lng], { animate: true, duration: 0.42 });
      return;
    }
    map.flyTo([focus.lat, focus.lng], targetZoom, { duration: 0.58 });
  } else {
    map.flyToBounds(getViewBounds(), { duration: 0.58, padding: [24, 24] });
  }
}

async function initMap() {
  if (!mapEl.value || !props.payload) return;

  map = L.map(mapEl.value, {
    zoomControl: false,
    attributionControl: false,
    minZoom: 6,
    maxZoom: 13,
    zoomSnap: 0.25,
    maxBounds: getViewBounds().pad(0.28),
    maxBoundsViscosity: 0.7,
  });
  zoomControl = L.control.zoom({ position: "topright" });
  zoomControl.addTo(map);
  // Shared canvas for scenic points — created once, reused on every rebuild.
  scenicRenderer = L.canvas({ padding: 0.5 });
  map.fitBounds(getViewBounds(), { padding: [24, 24] });

  const mapLarge = props.payload.assets?.mapLarge;
  if (mapLarge) {
    satelliteLayer = L.imageOverlay(mapLarge, getMapBounds(), { opacity: 0.95, className: "satellite-relief" });
    satelliteLayer.addTo(map);
  }

  if (props.payload.assets?.geojson) {
    buildCityMetrics();
    const geojson = await fetch(props.payload.assets.geojson).then((r) => r.json());
    outlineLayer = L.geoJSON(geojson, { style: outlineStyle, interactive: true });
    outlineLayer.eachLayer((layer) => {
      const name = layer.feature?.properties?.name;
      if (!name) return;
      featureByName.set(name, layer);
      const c = cityByName.get(name);
      if (c) {
        layer.bindTooltip(
          `<b>${c.label || name}</b><br/>${c.count} 处景区 · 均分 ${(c.avgScore || 0).toFixed(1)}`,
          { sticky: true, direction: "top", className: "leaflet-region-tip" },
        );
      }
      // Hover highlight — plain mode only (in rich mode the fill is invisible).
      layer.on("mouseover", () => {
        if (mapMode.value !== "plain") { layer.closeTooltip(); return; }
        // Don't recolor the selected region — keep its coral so 已选 stays distinct.
        if (props.activeCity && name === props.activeCity.name) return;
        layer.setStyle({ fillColor: "rgba(110, 243, 211, 0.5)", weight: 1.6, color: "#6ef3d3" });
      });
      layer.on("mouseout", () => outlineLayer.resetStyle(layer));
    });
    outlineLayer.addTo(map);
  }

  map.on("zoomend", updateCityRadii);

  // Hide the permanent city-name labels while the camera is moving. They are
  // DOM nodes Leaflet repositions every frame, so dropping them during a
  // pan/zoom removes the main per-frame cost and keeps dragging smooth.
  map.on("movestart zoomstart", () => mapEl.value && mapEl.value.classList.add("is-panning"));
  map.on("moveend zoomend", () => mapEl.value && mapEl.value.classList.remove("is-panning"));

  renderAll();
  applyFocus(props.mapFocus);

  resizeObserver = new ResizeObserver(() => map && map.invalidateSize());
  resizeObserver.observe(mapEl.value);
}

onMounted(() => {
  if (props.payload) void initMap();
});

watch(
  () => props.payload,
  (val) => {
    if (val && !map) void initMap();
  },
);

watch(
  () => [props.visibleFeatured, props.visibleCities, props.state.selectedId, props.state.focusKind],
  () => {
    if (!map) return;
    buildScenic();
    buildCities();
    buildSelected();
  },
);

watch(() => props.emphasisCity, () => refreshOutlineStyle());
watch(() => props.activeCity, () => {
  refreshOutlineStyle();
  buildCities();
  buildSelected();
});
watch(() => props.mapFocus?.token, () => applyFocus(props.mapFocus));

onBeforeUnmount(() => {
  if (resizeObserver) {
    resizeObserver.disconnect();
    resizeObserver = null;
  }
  if (map) {
    if (zoomControl) {
      zoomControl.remove();
      zoomControl = null;
    }
    map.remove();
    map = null;
  }
});
</script>

<style scoped>
.leaflet-shell {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 520px;
  border-radius: 24px;
  overflow: hidden;
  background: radial-gradient(circle at 50% 42%, rgba(94, 215, 255, 0.06), transparent 46%), linear-gradient(180deg, rgba(8, 16, 24, 0.4), rgba(6, 11, 17, 0.78));
  box-shadow: inset 0 0 0 1px rgba(157, 214, 255, 0.12), 0 35px 120px rgba(0, 0, 0, 0.38);
}
.leaflet-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  background: transparent;
}
.map-modes {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 610;
  display: inline-flex;
  padding: 3px;
  border-radius: 999px;
  border: 1px solid rgba(157, 214, 255, 0.18);
  background: rgba(8, 17, 24, 0.92);
}
.map-modes button {
  padding: 6px 14px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  font-size: 12px;
  cursor: pointer;
  transition: color 0.2s ease, background 0.2s ease;
}
.map-modes button.active {
  color: #07131a;
  background: var(--teal);
  font-weight: 600;
}
.map-reset {
  position: absolute;
  right: 14px;
  bottom: 14px;
  z-index: 610;
  padding: 7px 14px;
  border-radius: 999px;
  border: 1px solid rgba(157, 214, 255, 0.22);
  background: rgba(8, 17, 24, 0.92);
  color: #cfe6f5;
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.2s ease, color 0.2s ease;
}
.map-reset:hover {
  border-color: rgba(110, 243, 211, 0.5);
  color: #fff;
}
.map-title-float {
  transition: opacity 0.36s ease, transform 0.36s ease, filter 0.36s ease;
}
.map-title-float.show {
  filter: none;
}
.map-title-float:not(.show) {
  opacity: 0.26;
  transform: translateY(-4px);
}
</style>

<style>
.leaflet-container {
  background: transparent;
  font: inherit;
}
/* Suppress the browser focus outline on clickable vector layers — on an SVG
   path it draws as the path's bounding RECTANGLE (the stray white box around a
   selected region). These aren't keyboard-nav controls; sidebar cards keep
   their own teal focus ring. */
.leaflet-interactive:focus,
.leaflet-interactive:focus-visible { outline: none; }
/* 2.5D depth touches ------------------------------------------------------- */
/* #1 Province outline lifts off the backdrop with a soft drop shadow. */
.province-outline { filter: drop-shadow(0 7px 14px rgba(0, 0, 0, 0.5)); }
/* #2 Selected city gets a coral glow ring on top of its highlight. */
.city-active { filter: drop-shadow(0 0 7px rgba(255, 142, 114, 0.9)); }
/* #3 Pop the hillshade already present in the satellite photo for relief. */
.satellite-relief { filter: contrast(1.1) saturate(1.08) brightness(1.02); }
/* Region hover data bubble (plain mode choropleth). */
.leaflet-region-tip {
  background: rgba(8, 17, 24, 0.94);
  border: 1px solid rgba(157, 214, 255, 0.22);
  color: #e8f5ff;
  border-radius: 10px;
  padding: 6px 10px;
  font-size: 12px;
  line-height: 1.5;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
}
.leaflet-region-tip b { color: var(--teal); }
.leaflet-region-tip::before { display: none; }
/* In 地图模式(卫星) the choropleth region overlay must NOT swallow hovers meant
   for scenic/city points — otherwise the region bubble (城市·景区数) shadows each
   scenic's own name tooltip. Disable its hit-testing here; the data bubble stays
   active in 普通模式 where the choropleth is the feature. */
.leaflet-shell.mode-rich .province-outline { pointer-events: none; }
@media (prefers-reduced-motion: reduce) {
  .province-outline, .city-active { filter: none; }
}
.leaflet-city-label {
  background: transparent;
  border: none;
  box-shadow: none;
  color: #dff4ff;
  font-size: 11px;
  font-weight: 600;
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.85);
}
.leaflet-city-label::before { display: none; }
/* Drop the label layer during camera motion so panning stays smooth. */
.leaflet-container.is-panning .leaflet-tooltip-pane { display: none; }
/* Hide the coral selection marker / active-city ring while the camera moves, so
   you don't see the fixed-radius circleMarker scale with the zoom animation and
   then snap back to size at zoomend. It fades back in once the camera settles. */
.leaflet-selected-pulse, .leaflet-selected-core, .city-active { transition: opacity 0.22s ease; }
.leaflet-container.is-panning .leaflet-selected-pulse,
.leaflet-container.is-panning .leaflet-selected-core,
.leaflet-container.is-panning .city-active { opacity: 0 !important; }
.leaflet-city-capital { color: #fff; }
.capital-star {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  line-height: 1;
  color: #ffcf67;
  text-shadow: 0 0 8px rgba(255, 207, 103, 0.85), 0 1px 2px rgba(0, 0, 0, 0.6);
  pointer-events: none;
}
.leaflet-scenic-tip {
  background: rgba(8, 17, 24, 0.96);
  border: 1px solid rgba(157, 214, 255, 0.24);
  border-radius: 12px;
  color: #e8f3fb;
  font-size: 12px;
}
.leaflet-scenic-tip::before { display: none; }
.leaflet-selected-core {
  filter: drop-shadow(0 0 10px rgba(255, 142, 114, 0.55));
}
.leaflet-selected-pulse {
  transform-box: fill-box;
  transform-origin: center;
  animation: selectedPulseBreath 2.4s ease-out infinite;
}
.leaflet-control-zoom a {
  background: rgba(8, 17, 24, 0.82);
  color: #cfe6f5;
  border-color: rgba(157, 214, 255, 0.2);
}
.leaflet-control-zoom a:hover {
  background: rgba(14, 27, 38, 0.92);
}
.leaflet-shell .leaflet-top.leaflet-right {
  top: 70px;
  right: 12px;
}
@keyframes selectedPulseBreath {
  0% {
    opacity: 0.42;
    transform: scale(0.86);
  }
  60% {
    opacity: 0.1;
    transform: scale(1.18);
  }
  100% {
    opacity: 0;
    transform: scale(1.32);
  }
}
</style>
