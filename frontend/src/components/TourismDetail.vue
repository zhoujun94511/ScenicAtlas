<template>
  <section class="panel detail">
    <dv-border-box-13
      class="panel-frame"
      :color="['rgba(110, 243, 211, 0.4)', 'rgba(94, 215, 255, 0.22)']"
      background-color="transparent"
    />
    <Transition name="detail-fade" mode="out-in">
      <div class="detail-hero" v-if="activeRecord?.image" :key="activeRecord.image">
        <img
          :src="activeRecord.image"
          :alt="activeRecord.name"
          loading="lazy"
          class="zoomable"
          @click="$emit('view-image', { src: activeRecord.image, alt: activeRecord.name })"
        />
        <span class="detail-hero__badge">5A</span>
      </div>
    </Transition>
    <div class="detail-header">
      <Transition name="detail-fade" mode="out-in">
        <h2 class="detail-title" :key="activeRecord?.id || 'none'">{{ activeRecord?.name || "加载中" }}</h2>
      </Transition>
      <div class="detail-sub">
        <span v-for="tag in detailTags" :key="tag">{{ tag }}</span>
      </div>
    </div>

    <div class="detail-body" ref="bodyEl">
      <div class="detail-grid">
        <div v-for="item in detailStats" :key="item.k" class="detail-stat">
          <div class="k">{{ item.k }}</div>
          <div class="v">{{ item.v }}</div>
        </div>
      </div>

      <div class="text-block">
        <h4>景区简介</h4>
        <p v-if="detailSummary">{{ detailSummary }}</p>
        <div v-if="detailFacts.length" class="fact-list">
          <div v-for="fact in detailFacts" :key="fact.k" class="fact-row">
            <span class="fact-k">{{ fact.k }}</span>
            <span class="fact-v">{{ fact.v }}</span>
          </div>
        </div>
      </div>

      <div class="text-block">
        <h4>同城高分景点 <span class="text-block__count" v-if="detailCityTop.length">{{ detailCityTop.length }}</span></h4>
        <div class="mini-list" ref="miniEl">
          <div
            v-for="item in detailCityTop"
            :key="item.id"
            class="mini-item"
            :class="{ active: selectedId === item.id, 'is-selected': selectedId === item.id }"
            @click="$emit('select-record', item)"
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
              <div class="row">
                <span>{{ item.name }}</span>
                <span>{{ item.score }} 分</span>
              </div>
              <div class="sub">
                {{ item.level }} · {{ item.category || "文旅景点" }} · {{ item.summary || "暂无介绍" }}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { nextTick, ref, watch } from "vue";

const props = defineProps({
  activeRecord: { type: Object, default: null },
  detailTags: { type: Array, required: true },
  detailSummary: { type: String, required: true },
  detailFacts: { type: Array, default: () => [] },
  detailStats: { type: Array, required: true },
  detailCityTop: { type: Array, required: true },
  selectedId: { type: String, default: null },
})

defineEmits(["select-record", "view-image"])

const bodyEl = ref(null);
const miniEl = ref(null);

// Switching CITY → start at the top. Selecting another scenic within the SAME
// city → scroll that scenic's item into view (follow the selection) rather than
// resetting to top or freezing in place.
let prevCity = null;
let prevId = null;
watch(
  () => props.activeRecord,
  async (rec) => {
    const city = rec?.city ?? null;
    const id = rec?.id ?? null;
    await nextTick();
    if (city !== prevCity) {
      if (bodyEl.value) bodyEl.value.scrollTop = 0;
      if (miniEl.value) miniEl.value.scrollTop = 0;
    } else if (id !== prevId) {
      const active = miniEl.value?.querySelector(".mini-item.active");
      if (active) active.scrollIntoView({ block: "center" });
    }
    prevCity = city;
    prevId = id;
  },
  { immediate: true },
);
</script>
