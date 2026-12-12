<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = defineProps<{ name: string; city: string; sources: string[]; loading?: boolean }>()
const emit = defineEmits<{ exhausted: [] }>()
const failed = ref<string[]>([])
const source = computed(() => props.sources.find((url) => url && !failed.value.includes(url)))
watch(() => `${props.city}:${props.name}`, () => { failed.value = [] })
function onError() {
  if (source.value) failed.value = [...failed.value, source.value]
  if (!source.value) emit('exhausted')
}
</script>

<template>
  <figure class="attraction-photo">
    <img v-if="source" :src="source" :alt="`${name}景点图片`" loading="lazy"
      referrerpolicy="no-referrer" @error="onError" />
    <template v-else>
      <svg viewBox="0 0 960 420" preserveAspectRatio="xMidYMid slice" role="img"
        :aria-label="`${name}旅行示意插画，非景点实拍`">
        <rect width="960" height="420" fill="#eef3e8" />
        <circle cx="761" cy="91" r="47" fill="#e8b579" />
        <path d="M0 252 189 90 380 264 566 105 777 279 960 167V420H0Z" fill="#b3c8b6" />
        <path d="M0 310 174 213 371 318 551 193 758 316 960 244V420H0Z" fill="#789e8c" />
        <path d="M0 344Q280 268 497 349T960 329V420H0Z" fill="#427f78" />
        <path d="M439 420Q479 347 569 314Q610 302 642 274" fill="none" stroke="#d5e8de" stroke-width="23" />
        <g fill="#f9f4df" stroke="#3b665c" stroke-width="4">
          <path d="M218 295V211H325V295Z" /><path d="M201 213 270 165 342 213Z" fill="#d79565" />
          <path d="M258 295V253H286V295Z" fill="#48796b" />
          <path d="M353 301V237H401V301Z" /><path d="M344 237 377 210 410 237Z" fill="#d79565" />
        </g>
        <g fill="#326a5f"><path d="M116 297 151 206 184 297Z" /><path d="M808 314 849 201 892 314Z" /></g>
        <g fill="none" stroke="#617f70" stroke-width="3" stroke-linecap="round">
          <path d="M445 82q12-12 24 0q12-12 24 0M523 65q10-10 20 0q10-10 20 0" />
        </g>
      </svg>
      <figcaption>
        <span class="photo-fallback-name">{{ city }} · {{ name }}</span>
        <span class="photo-fallback-note">{{ loading ? '正在补充景点图片 · 当前为示意插画' : '旅行示意插画 · 非景点实拍' }}</span>
      </figcaption>
    </template>
  </figure>
</template>

<style scoped>
.attraction-photo { position:relative; width:100%; height:100%; margin:0; }
.attraction-photo svg { display:block; width:100%; height:100%; }
figcaption { position:absolute; inset:auto 0 0; padding:16px 20px; display:flex; flex-wrap:wrap; gap:6px 16px; align-items:center; justify-content:space-between; color:white; background:linear-gradient(transparent,rgba(18,57,49,.9)); }
.photo-fallback-name { font-size:18px; font-weight:600; }
.photo-fallback-note { font-size:12px; }
</style>
