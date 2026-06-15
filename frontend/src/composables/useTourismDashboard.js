import { computed, onBeforeUnmount, reactive, ref, watch } from "vue";

export const levelOptions = ["ALL", "5A", "4A", "3A", "2A"];

const LEVEL_RANK = { "5A": 4, "4A": 3, "3A": 2, "2A": 1 };
function levelRank(level) {
  return LEVEL_RANK[level] || 0;
}

export function useTourismDashboard() {
  const payload = ref(null);
  const cityDetail = ref(null);
  const recordDetail = ref(null);
  const searchState = reactive({
    loading: false,
    error: "",
    scenic: [],
    cities: [],
    updatedAt: 0,
    query: "",
  });

  const state = reactive({
    level: "ALL",
    query: "",
    cityId: null,
    hoveredCityId: null,
    selectedId: null,
    // "city" = a city is the active selection (highlight the city bubble);
    // "scenic" = the user picked a specific scenic (drop the coral pin on it).
    focusKind: "city",
    lastUserAt: Date.now(),
  });

  // The map (ECharts) watches this token-stamped object and recenters/zooms
  // the geo coordinate system. `zoom` is an ECharts geo zoom multiplier.
  // `token` forces the watcher to fire even when the same target is re-picked.
  const mapFocus = ref({ lng: null, lat: null, zoom: 1, preserveZoom: false, token: 0 });
  let focusToken = 0;
  let cameraEntered = false;

  const tooltip = reactive({
    show: false,
    x: 0,
    y: 0,
    title: "",
    body: "",
  });

  let searchTimer = null;
  let searchRequestId = 0;

  const recordsById = computed(() => new Map((payload.value?.records || []).map((item) => [item.id, item])));
  const cities = computed(() => payload.value?.cities || []);

  function resolveCityByRef(cityRef, pool = cities.value) {
    if (!cityRef) return null;
    return pool.find((item) => item.id === cityRef || item.name === cityRef || item.label === cityRef) || null;
  }

  function resolveCityName(cityRef) {
    return resolveCityByRef(cityRef)?.name || null;
  }

  function normalizeSearchText(value) {
    return String(value || "")
      .trim()
      .toLowerCase()
      .replace(/\s+/g, "")
      .replace(/[市县区州盟旗地区自治州特别行政区]/g, "");
  }

  function findExactCityMatch(query, pool = cities.value) {
    const target = normalizeSearchText(query);
    if (!target) return null;
    return pool.find((item) => {
      const name = normalizeSearchText(item.name);
      const label = normalizeSearchText(item.label);
      return name === target || label === target || name.includes(target) || target.includes(name);
    }) || null;
  }

  function findExactScenicMatch(query, pool = payload.value?.records || []) {
    const target = normalizeSearchText(query);
    if (!target) return null;
    return pool.find((item) => {
      const name = normalizeSearchText(item.name);
      return name === target || name.includes(target) || target.includes(name);
    }) || null;
  }

  const activeRecord = computed(() => {
    return recordDetail.value?.record
      || recordsById.value.get(state.selectedId)
      || payload.value?.topScenic?.[0]
      || payload.value?.records?.[0]
      || null;
  });

  const activeCity = computed(() => {
    return cityDetail.value?.city
      || resolveCityByRef(state.cityId)
      || resolveCityByRef(activeRecord.value?.city)
      || null;
  });

  const searchActive = computed(() => Boolean(state.query.trim() || state.level !== "ALL"));
  const searchCities = computed(() => searchState.cities || []);
  const searchScenic = computed(() => searchState.scenic || []);
  const searchCityMatch = computed(() => findExactCityMatch(state.query, searchCities.value) || findExactCityMatch(state.query, cities.value));
  const searchScenicMatch = computed(() => findExactScenicMatch(state.query, searchScenic.value) || findExactScenicMatch(state.query, payload.value?.records || []));
  const searchMode = computed(() => {
    if (!searchActive.value) return "none";
    if (searchCityMatch.value && !searchScenicMatch.value) return "city";
    if (searchScenicMatch.value && !searchCityMatch.value) return "scenic";
    if (searchCityMatch.value && searchScenicMatch.value) return "mixed";
    if (searchScenic.value.length > searchCities.value.length) return "scenic";
    return "city";
  });

  const searchSummary = computed(() => {
    if (searchState.loading) return "正在检索城市与景区命中...";
    if (searchState.error) return `搜索失败：${searchState.error}`;
    if (!searchActive.value) return "输入城市或景区关键词";
    const modeLabel = searchMode.value === "city"
      ? "城市"
      : searchMode.value === "scenic"
        ? "景区"
        : searchMode.value === "mixed"
          ? "混合"
          : "结果";
    return `${modeLabel}命中 ${searchState.cities.length} 个城市，${searchState.scenic.length} 个景区。`;
  });

  const detailTags = computed(() => {
    const record = activeRecord.value;
    if (!record) return [];
    return [
      record.city,
      `${record.level} · ${record.recommendScore ?? record.score ?? 0} 分`,
      record.category || "文旅景点",
    ].filter(Boolean);
  });

  // Intro paragraph = just the summary sentence. The other attributes are
  // returned separately (detailFacts) so the panel can show them as labelled
  // rows instead of one run-on paragraph.
  const detailSummary = computed(() => activeRecord.value?.summary || "");

  const detailFacts = computed(() => {
    const record = activeRecord.value;
    if (!record) return [];
    const facts = [];
    if (record.reason) facts.push({ k: "推荐理由", v: record.reason });
    const seasons = Array.isArray(record.bestSeason) ? record.bestSeason.join(" / ") : "";
    if (seasons) facts.push({ k: "最佳季节", v: seasons });
    const suitable = Array.isArray(record.suitableFor) ? record.suitableFor.join(" / ") : "";
    if (suitable) facts.push({ k: "适合人群", v: suitable });
    const tags = Array.isArray(record.tags) ? record.tags.slice(0, 6).join(" / ") : "";
    if (tags) facts.push({ k: "标签", v: tags });
    return facts;
  });

  const detailStats = computed(() => {
    const record = activeRecord.value;
    if (!record) return [];
    return [
      { k: "游览时长", v: record.playTime || "未知" },
      { k: "门票", v: record.ticketPrice || "未知" },
      { k: "开放时间", v: record.openingHours || "未知" },
      { k: "地址", v: record.address || "未知" },
    ];
  });

  const detailCityTop = computed(() => {
    // Full same-city list, INCLUDING the one currently open (highlighted, so
    // selecting scenics can scroll-follow to it). Prefer the loaded city detail
    // (backend-sorted). Before a city is explicitly selected cityDetail is null —
    // derive the full list from the payload instead of activeCity.topItems,
    // which only held 6 (that mismatch was why the default showed 6 vs 62).
    if (cityDetail.value?.records?.length) return cityDetail.value.records.slice();
    const cityName = activeRecord.value?.city;
    if (!cityName || !payload.value) return [];
    return payload.value.records
      .filter((r) => r.city === cityName)
      .sort((a, b) => (b.score - a.score) || (levelRank(b.level) - levelRank(a.level)) || a.name.localeCompare(b.name));
  });

  const searchCityRecords = computed(() => {
    const cityName = searchCityMatch.value?.name || resolveCityName(state.cityId);
    if (!cityName || !payload.value) return [];
    return payload.value.records
      .filter((item) => item.city === cityName)
      .sort((a, b) => (b.score - a.score) || a.name.localeCompare(b.name));
  });

  const baseFilteredRecords = computed(() => {
    if (!payload.value) return [];
    const q = state.query.trim().toLowerCase();
    return payload.value.records.filter((item) => {
      if (state.level !== "ALL" && item.level !== state.level) return false;
      if (q) {
        const haystack = [
          item.name,
          item.city,
          item.category,
          item.summary,
          (item.tags || []).join(" "),
        ].join(" ").toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  });

  const levelFilteredRecords = computed(() => {
    if (!payload.value) return [];
    if (searchActive.value) {
      return searchScenic.value;
    }
    return baseFilteredRecords.value;
  });

  const visibleCities = computed(() => {
    if (!payload.value) return [];
    if (searchActive.value) {
      return searchCities.value.slice().sort(
        (a, b) => (b.visibleCount ?? 0) - (a.visibleCount ?? 0) || (b.count ?? 0) - (a.count ?? 0) || (b.avgScore ?? 0) - (a.avgScore ?? 0),
      );
    }
    const visible = new Map();
    baseFilteredRecords.value.forEach((item) => {
      visible.set(item.city, (visible.get(item.city) || 0) + 1);
    });
    return cities.value
      .map((city) => ({ ...city, visibleCount: visible.get(city.name) || 0 }))
      .filter((city) => city.visibleCount > 0 || !state.query.trim())
      .sort((a, b) => (b.visibleCount - a.visibleCount) || (b.count - a.count) || (b.avgScore - a.avgScore));
  });

  // The scenic points drawn on the map. Without an active filter we show the
  // full record set (ECharts handles thousands of points and progressive
  // rendering); under a filter/search we show only what matched.
  const visibleFeatured = computed(() => {
    if (!payload.value) return [];
    if (searchActive.value) {
      if (searchMode.value === "city" && searchCityRecords.value.length) {
        return searchCityRecords.value;
      }
      return searchScenic.value;
    }
    // Keep the map calm by default: show only city bubbles. Scenic points
    // appear once a city is selected (click a city dot / hot-city card, or
    // pick a record). Otherwise the 864 markers turn the map into noise.
    const selectedCity = resolveCityByRef(state.cityId);
    if (selectedCity) {
      return payload.value.records.filter((item) => item.city === selectedCity.name);
    }
    return [];
  });

  const emphasisCity = computed(() => {
    return state.hoveredCityId
      || state.cityId
      || activeRecord.value?.city
      || payload.value?.stats?.topCityId
      || payload.value?.stats?.topCity
      || null;
  });

  const footerText = computed(() => {
    if (!payload.value) return "正在加载数据...";
    if (state.selectedId && activeRecord.value) {
      return `当前选中：${activeRecord.value.city} / ${activeRecord.value.name}`;
    }
    return "点击城市或景点查看详情";
  });

  // Default context city = 省会郑州 (falls back to the top-scored scenic if the
  // capital is somehow absent), so the dashboard opens centred on Zhengzhou.
  function defaultSelectedId(source = payload.value) {
    if (!source) return null;
    const capital = (source.cities || []).find((c) => c.name === "郑州市" || c.label === "郑州");
    const capitalRecord = capital?.hero?.id
      || (source.records || []).filter((r) => r.city === "郑州市").sort((a, b) => (b.score ?? 0) - (a.score ?? 0))[0]?.id;
    return capitalRecord || source.topScenic?.[0]?.id || source.records?.[0]?.id || null;
  }

  function loadData(nextPayload) {
    payload.value = nextPayload;
    // Start on a calm overview: a featured scenic drives the detail panel, but
    // no city is selected, so the map shows only city bubbles (+ heat) at first.
    state.selectedId = defaultSelectedId(nextPayload);
    state.cityId = null;
    state.focusKind = "city";
    cameraEntered = false;
  }

  function focusMap(lng, lat, zoom, preserveZoom = false, cityName = null) {
    if (!Number.isFinite(lng) || !Number.isFinite(lat)) return;
    focusToken += 1;
    // cityName, when set, tells the map to fitBounds to that city's polygon
    // (lng/lat/zoom are the fallback if the polygon can't be resolved).
    mapFocus.value = { lng, lat, zoom, preserveZoom, cityName, token: focusToken };
    if (!preserveZoom) {
      cameraEntered = true;
    }
  }

  function resetMapView() {
    // Back to the calm overview: drop the city selection (hides its scenic
    // points) and recenter on the whole province. Clearing the cached detail is
    // essential — otherwise activeCity keeps resolving to the stale city and the
    // selected ring never returns to the default (郑州).
    state.cityId = null;
    state.hoveredCityId = null;
    state.focusKind = "city";
    state.selectedId = defaultSelectedId();
    cityDetail.value = null;
    recordDetail.value = null;
    cameraEntered = false;
    focusToken += 1;
    mapFocus.value = { lng: null, lat: null, zoom: 1, preserveZoom: false, token: focusToken };
  }

  async function fetchJSON(path) {
    const response = await fetch(path);
    if (!response.ok) {
      throw new Error(`Request failed: ${path} (${response.status})`);
    }
    return response.json();
  }

  function focusCityByRef(cityRef, selectedId = null) {
    const city = resolveCityByRef(cityRef);
    if (!city) return;
    state.cityId = city.id;
    state.selectedId = selectedId || city.hero?.id || state.selectedId;
    state.focusKind = "city";
    // Drop the stale record detail from a previously-viewed scenic so the
    // header reflects the new city's hero (activeRecord falls back to
    // selectedId) instead of keeping the old city's scenic.
    recordDetail.value = null;
    state.hoveredCityId = null;
    state.lastUserAt = Date.now();
    // Clicking a city zooms to fit its boundary polygon (always, even when
    // already zoomed in) so the city outline fills the viewport.
    focusMap(city.lng, city.lat, 8, false, city.name);
    void loadCityDetail(city.id);
  }

  function focusRecord(item) {
    const record = item?.id ? recordsById.value.get(item.id) || item : item;
    if (!record) return;
    state.selectedId = record.id;
    state.focusKind = "scenic";
    const city = resolveCityByRef(record.city);
    state.cityId = city?.id || state.cityId;
    state.hoveredCityId = null;
    state.lastUserAt = Date.now();
    const lng = Number(record.lng ?? city?.lng);
    const lat = Number(record.lat ?? city?.lat);
    focusMap(lng, lat, 9.2, cameraEntered);
    void loadRecordDetail(record.id);
    // Strictly id-based: only load city detail when we resolved a city id,
    // never fall back to the raw city name.
    if (city?.id) void loadCityDetail(city.id);
  }

  function applySearchFocus(detail = null) {
    const query = state.query.trim();
    if (!query || !payload.value) return;

    const cityPool = Array.isArray(detail?.cities) ? detail.cities : searchCities.value;
    const scenicPool = Array.isArray(detail?.scenic) ? detail.scenic : searchScenic.value;
    const cityMatch = findExactCityMatch(query, cityPool) || findExactCityMatch(query, cities.value);
    const scenicMatch = findExactScenicMatch(query, scenicPool) || findExactScenicMatch(query, payload.value.records);

    if (cityMatch && (searchMode.value === "city" || !scenicMatch)) {
      focusCityByRef(cityMatch.id || cityMatch.name, cityMatch.hero?.id || null);
      return;
    }

    if (scenicMatch) {
      focusRecord(scenicMatch);
      return;
    }

    if (cityPool.length === 1 && scenicPool.length === 0 && cityPool[0]) {
      focusCityByRef(cityPool[0].id || cityPool[0].name, cityPool[0].hero?.id || null);
      return;
    }

    if (scenicPool.length === 1 && cityPool.length === 0) {
      focusRecord(scenicPool[0]);
    }
  }

  async function load() {
    const nextPayload = await fetchJSON("/api/bootstrap");
    loadData(nextPayload);
  }

  async function runSearch() {
    if (!payload.value) return;
    const hasFilters = searchActive.value;
    if (!hasFilters) {
      searchState.scenic = [];
      searchState.cities = [];
      searchState.error = "";
      searchState.loading = false;
      searchState.query = "";
      return;
    }

    const requestId = ++searchRequestId;
    searchState.loading = true;
    searchState.error = "";
    searchState.query = state.query.trim();

    const params = new URLSearchParams();
    // No limit => backend returns every match, so summary counts and map points
    // always reflect the real total regardless of dataset size.
    if (state.query.trim()) params.set("q", state.query.trim());
    if (state.level !== "ALL") params.set("level", state.level);

    try {
      const detail = await fetchJSON(`/api/search?${params.toString()}`);
      if (requestId !== searchRequestId) return;
      searchState.scenic = Array.isArray(detail.scenic) ? detail.scenic : [];
      searchState.cities = Array.isArray(detail.cities) ? detail.cities : [];
      searchState.updatedAt = Date.now();
      applySearchFocus(detail);
    } catch (error) {
      if (requestId !== searchRequestId) return;
      searchState.error = error instanceof Error ? error.message : String(error);
      searchState.scenic = [];
      searchState.cities = [];
    } finally {
      if (requestId === searchRequestId) {
        searchState.loading = false;
      }
    }
  }

  async function loadCityDetail(cityRef) {
    if (!cityRef) return null;
    const detail = await fetchJSON(`/api/cities/${encodeURIComponent(cityRef)}`);
    cityDetail.value = detail;
    return detail;
  }

  async function loadRecordDetail(id) {
    if (!id) return null;
    const detail = await fetchJSON(`/api/scenic/${encodeURIComponent(id)}`);
    recordDetail.value = detail;
    return detail;
  }

  watch(
    // Deliberately NOT watching state.cityId: search results depend only on
    // query + level. Selecting a city must not re-fire /api/search — it would
    // return identical results and waste a round-trip on every city click.
    () => [state.query, state.level],
    () => {
      if (searchTimer) {
        clearTimeout(searchTimer);
      }
      searchTimer = window.setTimeout(() => {
        void runSearch();
      }, 260);
    },
    { immediate: true },
  );

  onBeforeUnmount(() => {
    if (searchTimer) {
      clearTimeout(searchTimer);
      searchTimer = null;
    }
  });

  function isCityActive(name) {
    return Boolean(emphasisCity.value && (emphasisCity.value === name || emphasisCity.value === resolveCityByRef(name)?.id));
  }

  function setLevel(level) {
    state.level = level;
    state.cityId = null;
    state.lastUserAt = Date.now();
  }

  function resetFilters() {
    state.level = "ALL";
    state.query = "";
    state.cityId = null;
    state.hoveredCityId = null;
    state.lastUserAt = Date.now();
    state.selectedId = defaultSelectedId();
    cityDetail.value = null;
    recordDetail.value = null;
    searchState.scenic = [];
    searchState.cities = [];
    searchState.error = "";
    searchState.loading = false;
    searchState.query = "";
    resetMapView();
  }

  function focusTopCity() {
    state.level = "ALL";
    state.query = "";
    const topCityName = payload.value?.stats?.topCity || "";
    focusCityByRef(payload.value?.stats?.topCityId || topCityName, payload.value?.topScenic?.[0]?.id || null);
  }

  function toggleCity(city) {
    if (state.cityId === city.id) {
      state.cityId = null;
      state.hoveredCityId = null;
      state.lastUserAt = Date.now();
      resetMapView();
      return;
    }
    focusCityByRef(city.id || city.name, city.hero?.id || null);
  }

  function selectRecord(item) {
    focusRecord(item);
  }

  function hoverCity(city, event) {
    state.hoveredCityId = city.id;
    state.lastUserAt = Date.now();
    tooltip.show = true;
    tooltip.x = Math.min(window.innerWidth - 340, event.clientX + 18);
    tooltip.y = Math.min(window.innerHeight - 140, event.clientY + 18);
    tooltip.title = city.label;
    tooltip.body = `${city.count} 处景区 · 可见 ${city.visibleCount ?? city.count} 处 · 平均 ${(city.avgScore ?? 0).toFixed(1)} 分`;
  }

  function hoverRecord(item, event) {
    state.hoveredCityId = resolveCityByRef(item.city)?.id || item.city;
    state.lastUserAt = Date.now();
    tooltip.show = true;
    tooltip.x = Math.min(window.innerWidth - 340, event.clientX + 18);
    tooltip.y = Math.min(window.innerHeight - 140, event.clientY + 18);
    tooltip.title = `${item.name} · ${item.level} · ${item.score} 分`;
    tooltip.body = `${item.city} | ${item.category || "文旅景点"}<br>${item.summary || "暂无介绍"}`;
  }

  function leaveHover() {
    tooltip.show = false;
    state.hoveredCityId = null;
    state.lastUserAt = Date.now();
  }

  return {
    payload,
    cityDetail,
    recordDetail,
    searchState,
    state,
    tooltip,
    mapFocus,
    recordsById,
    cities,
    activeRecord,
    activeCity,
    searchActive,
    searchCities,
    searchScenic,
    searchCityMatch,
    searchScenicMatch,
    searchMode,
    searchSummary,
    detailTags,
    detailSummary,
    detailFacts,
    detailStats,
    detailCityTop,
    searchCityRecords,
    levelFilteredRecords,
    visibleCities,
    visibleFeatured,
    emphasisCity,
    footerText,
    load,
    loadData,
    loadCityDetail,
    loadRecordDetail,
    runSearch,
    resetMapView,
    isCityActive,
    setLevel,
    resetFilters,
    focusTopCity,
    toggleCity,
    selectRecord,
    hoverCity,
    hoverRecord,
    leaveHover,
  };
}
