<script setup>
import { onMounted, onUnmounted, shallowRef, ref } from 'vue'

const styles = ['清雅', '华丽', '古朴', '灵动']
const query = ref('')
const response = shallowRef(null)
const loading = ref(false)
const error = ref(false)
let request

async function find(text = query.value, page = 0) {
  query.value = text
  request?.abort()
  const active = new AbortController()
  request = active
  loading.value = true
  error.value = false
  try {
    const params = new URLSearchParams({ q: text, page })
    const result = await fetch(`/api/artifacts?${params}`, { signal: active.signal })
    if (!result.ok) throw new Error(`HTTP ${result.status}`)
    const data = await result.json()
    if (request === active) response.value = data
  } catch {
    if (!active.signal.aborted) {
      response.value = null
      error.value = true
    }
  } finally {
    if (request === active) loading.value = false
  }
}

onMounted(() => find())
onUnmounted(() => request?.abort())
</script>

<template>
  <main class="shell museum" aria-labelledby="museum-title">
    <div class="museum-heading">
      <h1 id="museum-title" tabindex="-1">文物寻览</h1>
      <p>描述器形、颜色或纹样，找一件相近的文物。</p>
    </div>

    <form class="museum-search" @submit.prevent="find()">
      <label class="visually-hidden" for="artifact-query">描述你想看的文物或风格</label>
      <div class="museum-input">
        <input id="artifact-query" v-model="query" type="search" maxlength="200"
          placeholder="例如，像白菜一样的绿白色玉雕">
        <button class="primary" type="submit">找文物</button>
      </div>
      <div class="museum-styles" aria-label="按风格浏览">
        <button type="button" @click="find('')">看精选</button>
        <button v-for="style in styles" :key="style" type="button"
          :aria-pressed="response?.style === style" @click="find(style)">{{ style }}</button>
      </div>
    </form>

    <section class="museum-results" aria-labelledby="museum-results-title" :aria-busy="loading">
      <div class="museum-results-heading">
        <h2 id="museum-results-title">{{ response?.mode === 'featured' || !response ? '馆藏精选' : response.style ? `${response.style} · 按风格看` : '描述匹配' }}</h2>
        <button v-if="response?.mode === 'featured'" class="text-button" type="button" :disabled="loading"
          @click="find('', response.next_page)">换一批 ↻</button>
      </div>
      <p v-if="loading" class="muted" role="status">正在查找文物…</p>
      <p v-else-if="error" class="muted" role="status">文物暂时无法加载。<button class="text-button" type="button" @click="find()">重试</button></p>
      <template v-else-if="response">
        <p v-if="response.mode === 'literal'" class="muted" role="status">语义检索暂不可用，当前显示文字或风格匹配。</p>
        <p v-if="!response.results.length" class="muted" role="status">未找到匹配文物，试试品名或材质。</p>
        <span v-else class="visually-hidden" role="status">展示 {{ response.results.length }} 件文物</span>
        <ul v-if="response.results.length" class="artifact-grid" :class="{ 'artifact-grid-featured': response.mode === 'featured' }">
          <li v-for="(item, index) in response.results" :key="item.id" class="artifact">
            <div class="artifact-image">
              <img :src="item.image" :alt="item.title" :width="item.width" :height="item.height"
                :loading="index < 2 ? 'eager' : 'lazy'">
            </div>
            <div class="artifact-body">
              <p class="artifact-meta">{{ item.era }} <span>·</span> {{ item.category }}</p>
              <h3>{{ item.title }}</h3>
              <p v-if="response.mode === 'search'" class="artifact-match">
                {{ item.exact ? '精确命中 · ' : '' }}描述相似度 {{ (item.similarity * 100).toFixed(1) }}%
              </p>
              <p class="artifact-evidence"><strong>{{ item.style }}</strong>{{ item.evidence }}</p>
              <details class="artifact-details">
                <summary>馆藏说明节选</summary>
                <p>{{ item.description }}</p>
                <span>馆藏编号 {{ item.accession }}</span>
              </details>
              <p class="artifact-credit">
                <a :href="item.source" target="_blank" rel="noopener noreferrer">国立故宫博物院，台北 <span aria-hidden="true">↗</span></a>
                · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>
              </p>
            </div>
          </li>
        </ul>
      </template>
    </section>
  </main>
</template>

<style scoped>
.museum { padding-bottom: 48px; }
.museum-heading {
  padding: 32px clamp(20px, 5vw, 64px);
  margin-top: 24px;
  border-radius: 4px 4px 0 0;
  color: #fffaee;
  background: var(--ink-green);
}
.museum-heading h1 { font: 700 clamp(2rem, 5vw, 3.5rem)/1.12 var(--serif); letter-spacing: .1em; }
.museum-heading p { margin-top: 10px; color: #e4dac6; font-size: .88rem; line-height: 1.6; }
.museum-search { padding: 16px clamp(14px, 3vw, 26px); background: var(--panel); border: 1px solid var(--line); border-top: 0; }
.museum-input { display: flex; gap: 8px; }
.museum-input input { flex: 1; min-width: 0; border: 1px solid #d9cbb8; border-radius: 4px; padding: 9px 11px; background: #faf7ef; font: inherit; font-size: .86rem; color: var(--ink); }
.museum-input input:focus-visible { outline: 2px solid var(--red); outline-offset: 2px; }
.museum-input button { flex: none; }
.museum-styles { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 11px; }
.museum-styles button { border: 1px solid var(--line); border-radius: 3px; background: #f8f1e6; color: var(--red-dark); padding: 4px 10px; font-size: .8rem; }
.museum-styles button:hover, .museum-styles button[aria-pressed='true'] { border-color: var(--red); }
.museum-styles button[aria-pressed='true'] { background: #efe0cc; }
.museum-results { margin-top: 22px; }
.museum-results-heading { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; column-gap: 14px; margin-bottom: 11px; }
.museum-results-heading h2 { font: 700 1.2rem var(--serif); letter-spacing: .09em; }
.museum-results-heading button { font-size: .82rem; }
.artifact-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); align-items: start; gap: 15px; padding: 0; margin-top: 9px; list-style: none; }
.artifact-grid-featured { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.artifact { border: 1px solid var(--line); border-radius: 5px; background: var(--panel); overflow: hidden; }
.artifact-image { display: grid; place-items: center; aspect-ratio: 5 / 4; padding: 12px; background: #e9dfcc; border-bottom: 1px solid var(--line); }
.artifact-image img { display: block; width: 100%; height: 100%; min-height: 0; object-fit: contain; }
.artifact-body { padding: 12px 14px; overflow-wrap: anywhere; }
.artifact-body h3 { margin-top: 5px; font: 700 1.18rem/1.4 var(--serif); }
.artifact-meta, .artifact-match, .artifact-credit { color: var(--muted); font-size: .73rem; line-height: 1.6; }
.artifact-match { margin-top: 5px; color: var(--red-dark); font-variant-numeric: tabular-nums; }
.artifact-evidence { font-size: .83rem; line-height: 1.65; margin-top: 7px; }
.artifact-evidence strong { color: #405347; margin-right: .55em; }
.artifact-details { margin-top: 9px; border-top: 1px solid var(--line); padding-top: 8px; color: var(--ink); font-size: .83rem; line-height: 1.7; }
.artifact-details summary { color: var(--red-dark); cursor: pointer; }
.artifact-details p, .artifact-credit { margin-top: 6px; }
.artifact-details span { display: inline-block; color: var(--muted); font-size: .74rem; margin-top: 5px; }
.artifact-credit a { color: inherit; text-underline-offset: 2px; }
@media (max-width: 820px) { .artifact-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 480px) { .artifact-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
