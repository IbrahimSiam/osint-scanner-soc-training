<template>
  <div class="result-card" :class="{ expanded: isExpanded }">
    <div class="card-header" @click="toggleExpand">
      <div class="card-icon" :class="getCategoryClass(result.type)">
        <component :is="getIcon()" />
      </div>
      <div class="card-content">
        <div class="card-value">{{ result.value }}</div>
        <div class="card-meta">
          <span class="source-badge">{{ result.source }}</span>
          <span v-if="result.type" class="type-badge">{{ formatType(result.type) }}</span>
          <span v-if="result.site_name" class="site-badge">{{ result.site_name }}</span>
        </div>
      </div>
      <div class="card-actions">
        <button
          v-if="isLinkable"
          @click.stop="openLink"
          class="action-button"
          title="Open in new tab"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
            <polyline points="15 3 21 3 21 9" />
            <line x1="10" y1="14" x2="21" y2="3" />
          </svg>
        </button>
        <button
          @click.stop="copyValue"
          class="action-button"
          :class="{ copied: justCopied }"
          :title="justCopied ? 'Copied!' : 'Copy to clipboard'"
        >
          <svg v-if="!justCopied" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
          </svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="20 6 9 17 4 12" />
          </svg>
        </button>
        <button
          v-if="hasDetails"
          @click.stop="toggleExpand"
          class="action-button expand-button"
        >
          <svg :class="{ rotated: isExpanded }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="6 9 12 15 18 9" />
          </svg>
        </button>
      </div>
    </div>

    <!-- Expanded Details -->
    <transition name="expand">
      <div v-if="isExpanded && hasDetails" class="card-details">
        <div v-for="(value, key) in detailItems" :key="key" class="detail-row">
          <span class="detail-label">{{ formatKey(key) }}</span>
          <span class="detail-value">{{ formatDetailValue(value) }}</span>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref, computed, h } from 'vue'

const props = defineProps({
  result: {
    type: Object,
    required: true,
  },
  category: {
    type: String,
    default: 'other',
  },
})

const isExpanded = ref(false)
const justCopied = ref(false)

// Simple icon components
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
  h('line', { x1: '6', y1: '6', x2: '6.01', y2: '6' }),
  h('line', { x1: '6', y1: '18', x2: '6.01', y2: '18' }),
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

// Get icon based on category
function getIcon() {
  const iconMap = {
    emails: MailIcon,
    email: MailIcon,
    profiles: UserIcon,
    social_profile: UserIcon,
    email_registration: UserIcon,
    domains: GlobeIcon,
    domain: GlobeIcon,
    hosts: ServerIcon,
    hostname: ServerIcon,
    ips: HashIcon,
    ip_address: HashIcon,
    urls: LinkIcon,
    url: LinkIcon,
  }
  return iconMap[props.category] || iconMap[props.result.type] || FileIcon
}

// Get category class for styling
function getCategoryClass(type) {
  if (props.category === 'emails' || type?.includes('email')) return 'email'
  if (props.category === 'profiles' || type?.includes('profile') || type?.includes('social')) return 'profile'
  if (props.category === 'domains' || type?.includes('domain')) return 'domain'
  if (props.category === 'hosts' || type?.includes('host')) return 'host'
  if (props.category === 'ips' || type?.includes('ip')) return 'ip'
  if (props.category === 'urls' || type?.includes('url')) return 'url'
  return 'other'
}

// Check if value is a URL
const isLinkable = computed(() => {
  const value = props.result.value || ''
  return value.startsWith('http://') || value.startsWith('https://')
})

// Check if has additional details to show
const hasDetails = computed(() => {
  return Object.keys(detailItems.value).length > 0
})

// Get detail items (excluding common fields)
const detailItems = computed(() => {
  const exclude = ['value', 'source', 'type']
  const details = {}

  for (const [key, value] of Object.entries(props.result)) {
    if (!exclude.includes(key) && value !== null && value !== undefined && value !== '') {
      details[key] = value
    }
  }

  return details
})

// Format type for display
function formatType(type) {
  return type.replace(/_/g, ' ')
}

// Format key for display
function formatKey(key) {
  return key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())
}

// Format detail value
function formatDetailValue(value) {
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

// Toggle expansion
function toggleExpand() {
  if (hasDetails.value) {
    isExpanded.value = !isExpanded.value
  }
}

// Copy value to clipboard
async function copyValue() {
  try {
    await navigator.clipboard.writeText(props.result.value)
    justCopied.value = true
    setTimeout(() => {
      justCopied.value = false
    }, 2000)
  } catch (err) {
    console.error('Failed to copy:', err)
  }
}

// Open link in new tab
function openLink() {
  if (isLinkable.value) {
    window.open(props.result.value, '_blank', 'noopener,noreferrer')
  }
}
</script>

<style scoped>
.result-card {
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  transition: all 0.2s;
}

.result-card:hover {
  border-color: #3b82f6;
}

.result-card.expanded {
  border-color: #3b82f6;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem;
  cursor: pointer;
}

.card-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  border-radius: 6px;
  flex-shrink: 0;
}

.card-icon svg {
  width: 1rem;
  height: 1rem;
}

.card-icon.email {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.card-icon.profile {
  background: rgba(168, 85, 247, 0.2);
  color: #c084fc;
}

.card-icon.domain {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.card-icon.host {
  background: rgba(251, 146, 60, 0.2);
  color: #fb923c;
}

.card-icon.ip {
  background: rgba(251, 191, 36, 0.2);
  color: #fbbf24;
}

.card-icon.url {
  background: rgba(236, 72, 153, 0.2);
  color: #f472b6;
}

.card-icon.other {
  background: rgba(148, 163, 184, 0.2);
  color: #94a3b8;
}

.card-content {
  flex: 1;
  min-width: 0;
}

.card-value {
  color: #fff;
  font-size: 0.875rem;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
  margin-top: 0.25rem;
}

.source-badge,
.type-badge,
.site-badge {
  font-size: 0.625rem;
  font-weight: 500;
  padding: 0.125rem 0.375rem;
  border-radius: 4px;
  text-transform: capitalize;
}

.source-badge {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.type-badge {
  background: rgba(148, 163, 184, 0.2);
  color: #94a3b8;
}

.site-badge {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.card-actions {
  display: flex;
  gap: 0.25rem;
  flex-shrink: 0;
}

.action-button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 1.75rem;
  height: 1.75rem;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 4px;
  color: #64748b;
  cursor: pointer;
  transition: all 0.2s;
}

.action-button:hover {
  background: #2d3548;
  color: #fff;
}

.action-button.copied {
  color: #4ade80;
}

.action-button svg {
  width: 0.875rem;
  height: 0.875rem;
}

.expand-button svg {
  transition: transform 0.2s;
}

.expand-button svg.rotated {
  transform: rotate(180deg);
}

/* Expanded Details */
.card-details {
  border-top: 1px solid #2d3548;
  padding: 0.75rem;
  background: rgba(0, 0, 0, 0.2);
}

.detail-row {
  display: flex;
  justify-content: space-between;
  padding: 0.25rem 0;
  font-size: 0.75rem;
}

.detail-label {
  color: #64748b;
}

.detail-value {
  color: #94a3b8;
  text-align: right;
  max-width: 60%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Expand Transition */
.expand-enter-active,
.expand-leave-active {
  transition: all 0.2s ease;
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
  max-height: 0;
  padding-top: 0;
  padding-bottom: 0;
}
</style>
