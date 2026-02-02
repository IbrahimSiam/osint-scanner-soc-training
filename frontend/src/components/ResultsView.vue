<template>
  <div class="results-view">
    <div class="results-header">
      <h3>Scan Results</h3>
      <div class="header-stats">
        <span class="total-findings">{{ totalFindings }} findings</span>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="isLoading" class="loading-state">
      <div class="skeleton-tabs">
        <div class="skeleton skeleton-tab" v-for="i in 4" :key="i"></div>
      </div>
      <div class="skeleton-cards">
        <div class="skeleton skeleton-card" v-for="i in 5" :key="i"></div>
      </div>
    </div>

    <!-- Empty State -->
    <div v-else-if="!hasResults" class="empty-state">
      <svg class="empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <circle cx="11" cy="11" r="8" />
        <path d="m21 21-4.35-4.35" />
        <path d="M11 8v6" />
        <path d="M8 11h6" />
      </svg>
      <p>No results found</p>
      <span>The scan completed but didn't find any data</span>
    </div>

    <!-- Results Content -->
    <div v-else class="results-content">
      <!-- Category Tabs -->
      <div class="category-tabs">
        <button
          v-for="cat in availableCategories"
          :key="cat.category"
          class="category-tab"
          :class="{ active: activeCategory === cat.category }"
          @click="selectCategory(cat.category)"
        >
          <component :is="getCategoryIcon(cat.category)" class="tab-icon" />
          <span class="tab-label">{{ getCategoryLabel(cat.category) }}</span>
          <span class="tab-count">{{ cat.count }}</span>
        </button>
      </div>

      <!-- Results List -->
      <div class="results-list">
        <TransitionGroup name="list">
          <ResultCard
            v-for="(result, index) in filteredResults"
            :key="`${activeCategory}-${index}-${result.value}`"
            :result="result"
            :category="activeCategory"
          />
        </TransitionGroup>

        <!-- Load More -->
        <div v-if="hasMore" class="load-more">
          <button @click="loadMore" class="load-more-button">
            Load More ({{ remainingCount }} remaining)
          </button>
        </div>
      </div>

      <!-- Tools Summary -->
      <div v-if="toolsSummary && Object.keys(toolsSummary).length > 0" class="tools-summary">
        <h4>Tools Summary</h4>
        <div class="tools-grid">
          <div
            v-for="(info, tool) in toolsSummary"
            :key="tool"
            class="tool-summary-card"
            :class="{ 'has-error': info.error }"
          >
            <span class="tool-name">{{ formatToolName(tool) }}</span>
            <span v-if="info.has_results" class="tool-count">{{ info.result_count }} results</span>
            <span v-else-if="info.error" class="tool-error">Error</span>
            <span v-else class="tool-empty">No results</span>
          </div>
        </div>
      </div>

      <!-- Report Export -->
      <ReportExport
        :scanId="scanId"
        @exported="onReportExported"
        @error="onReportError"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, h } from 'vue'
import { useResults } from '../composables/useResults'
import ResultCard from './ResultCard.vue'
import ReportExport from './ReportExport.vue'

const props = defineProps({
  scanId: {
    type: String,
    required: true,
  },
})

const emit = defineEmits(['loaded', 'error'])

const {
  getResults,
  currentResults,
  isLoading,
  error,
  hasResults,
  availableCategories,
  totalFindings,
  getCategoryInfo,
} = useResults()

// Local state
const activeCategory = ref('')
const displayLimit = ref(20)

// Tool name mapping
const toolDisplayNames = {
  theharvester: 'theHarvester',
  sherlock: 'Sherlock',
  holehe: 'Holehe',
  spiderfoot: 'SpiderFoot',
  social_analyzer: 'Social Analyzer',
}

// Icon components
const MailIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('rect', { x: '2', y: '4', width: '20', height: '16', rx: '2' }),
  h('path', { d: 'm22 6-10 7L2 6' }),
])

const UserIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('circle', { cx: '12', cy: '8', r: '4' }),
  h('path', { d: 'M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2' }),
])

const GlobeIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('circle', { cx: '12', cy: '12', r: '10' }),
  h('path', { d: 'M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z' }),
  h('path', { d: 'M2 12h20' }),
])

const ServerIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('rect', { x: '2', y: '2', width: '20', height: '8', rx: '2', ry: '2' }),
  h('rect', { x: '2', y: '14', width: '20', height: '8', rx: '2', ry: '2' }),
])

const HashIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('line', { x1: '4', y1: '9', x2: '20', y2: '9' }),
  h('line', { x1: '4', y1: '15', x2: '20', y2: '15' }),
  h('line', { x1: '10', y1: '3', x2: '8', y2: '21' }),
  h('line', { x1: '16', y1: '3', x2: '14', y2: '21' }),
])

const LinkIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('path', { d: 'M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71' }),
  h('path', { d: 'M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71' }),
])

const FileIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('path', { d: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z' }),
  h('path', { d: 'M14 2v6h6' }),
])

// Get icon for category
function getCategoryIcon(category) {
  const iconMap = {
    emails: MailIcon,
    profiles: UserIcon,
    domains: GlobeIcon,
    hosts: ServerIcon,
    ips: HashIcon,
    urls: LinkIcon,
    usernames: UserIcon,
    other: FileIcon,
  }
  return iconMap[category] || FileIcon
}

// Get label for category
function getCategoryLabel(category) {
  return getCategoryInfo(category).label
}

// Format tool name
function formatToolName(tool) {
  return toolDisplayNames[tool] || tool
}

// Computed: filtered results for active category
const categoryResults = computed(() => {
  if (!currentResults.value?.categories || !activeCategory.value) {
    return []
  }
  return currentResults.value.categories[activeCategory.value] || []
})

// Computed: paginated results
const filteredResults = computed(() => {
  return categoryResults.value.slice(0, displayLimit.value)
})

// Computed: has more to load
const hasMore = computed(() => {
  return categoryResults.value.length > displayLimit.value
})

// Computed: remaining count
const remainingCount = computed(() => {
  return Math.max(0, categoryResults.value.length - displayLimit.value)
})

// Computed: tools summary
const toolsSummary = computed(() => {
  return currentResults.value?.raw_tools || {}
})

// Select category
function selectCategory(category) {
  activeCategory.value = category
  displayLimit.value = 20
}

// Load more results
function loadMore() {
  displayLimit.value += 20
}

// Load results on mount
onMounted(async () => {
  await loadResults()
})

// Watch for scanId changes
watch(() => props.scanId, async (newId) => {
  if (newId) {
    await loadResults()
  }
})

// Load results
async function loadResults() {
  try {
    await getResults(props.scanId)

    // Select first available category
    if (availableCategories.value.length > 0) {
      activeCategory.value = availableCategories.value[0].category
    }

    emit('loaded', currentResults.value)
  } catch (err) {
    emit('error', err.message)
  }
}

// Report export handlers
function onReportExported(data) {
  console.log('Report exported:', data.format, data.filename)
}

function onReportError(message) {
  emit('error', message)
}
</script>

<style scoped>
.results-view {
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 16px;
  padding: 1.5rem;
}

.results-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1.5rem;
}

.results-header h3 {
  color: #fff;
  font-size: 1rem;
  font-weight: 600;
  margin: 0;
}

.total-findings {
  font-size: 0.875rem;
  color: #4ade80;
  font-weight: 500;
}

/* Loading State */
.loading-state {
  padding: 1rem 0;
}

.skeleton-tabs {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}

.skeleton-tab {
  width: 100px;
  height: 36px;
  border-radius: 8px;
}

.skeleton-cards {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.skeleton-card {
  height: 60px;
  border-radius: 8px;
}

.skeleton {
  background: linear-gradient(90deg, #2d3548 25%, #3d4558 50%, #2d3548 75%);
  background-size: 200% 100%;
  animation: shimmer 1.5s infinite;
}

@keyframes shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

/* Empty State */
.empty-state {
  text-align: center;
  padding: 3rem 1rem;
  color: #64748b;
}

.empty-icon {
  width: 4rem;
  height: 4rem;
  margin-bottom: 1rem;
  opacity: 0.5;
}

.empty-state p {
  color: #94a3b8;
  font-weight: 500;
  margin-bottom: 0.25rem;
}

.empty-state span {
  font-size: 0.875rem;
}

/* Category Tabs */
.category-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 1rem;
}

.category-tab {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  color: #94a3b8;
  padding: 0.5rem 0.75rem;
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
}

.category-tab:hover {
  border-color: #3b82f6;
  color: #fff;
}

.category-tab.active {
  background: rgba(59, 130, 246, 0.15);
  border-color: #3b82f6;
  color: #60a5fa;
}

.tab-icon {
  width: 0.875rem;
  height: 0.875rem;
}

.tab-count {
  background: #2d3548;
  padding: 0.125rem 0.375rem;
  border-radius: 4px;
  font-weight: 600;
}

.category-tab.active .tab-count {
  background: rgba(59, 130, 246, 0.3);
}

/* Results List */
.results-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  max-height: 400px;
  overflow-y: auto;
}

/* List Transition */
.list-enter-active,
.list-leave-active {
  transition: all 0.3s ease;
}

.list-enter-from,
.list-leave-to {
  opacity: 0;
  transform: translateX(-10px);
}

/* Load More */
.load-more {
  padding: 1rem;
  text-align: center;
}

.load-more-button {
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  color: #94a3b8;
  padding: 0.5rem 1rem;
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
}

.load-more-button:hover {
  border-color: #3b82f6;
  color: #fff;
}

/* Tools Summary */
.tools-summary {
  margin-top: 1.5rem;
  padding-top: 1rem;
  border-top: 1px solid #2d3548;
}

.tools-summary h4 {
  color: #94a3b8;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.75rem;
}

.tools-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 0.5rem;
}

.tool-summary-card {
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  padding: 0.5rem;
  text-align: center;
}

.tool-summary-card.has-error {
  border-color: rgba(239, 68, 68, 0.3);
}

.tool-name {
  display: block;
  color: #fff;
  font-size: 0.75rem;
  font-weight: 500;
  margin-bottom: 0.25rem;
}

.tool-count {
  font-size: 0.625rem;
  color: #4ade80;
}

.tool-error {
  font-size: 0.625rem;
  color: #f87171;
}

.tool-empty {
  font-size: 0.625rem;
  color: #64748b;
}
</style>
