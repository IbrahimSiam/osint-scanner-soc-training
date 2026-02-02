<template>
  <div class="report-export">
    <div class="export-header">
      <h4>Export Report</h4>
      <p class="training-notice">Training use only</p>
    </div>

    <div class="format-grid">
      <button
        v-for="format in REPORT_FORMATS"
        :key="format.value"
        class="format-button"
        :class="{ generating: isGenerating && activeFormat === format.value }"
        :disabled="isBusy"
        @click="handleExport(format.value)"
      >
        <div class="format-icon">
          <component :is="getIcon(format.icon)" />
        </div>
        <div class="format-info">
          <span class="format-label">{{ format.label }}</span>
          <span class="format-desc">{{ format.description }}</span>
        </div>
        <div class="format-action">
          <svg v-if="isGenerating && activeFormat === format.value" class="spinner" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 12a9 9 0 1 1-6.219-8.56" />
          </svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>
        </div>
      </button>
    </div>

    <!-- Error Message -->
    <div v-if="error" class="error-message">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <circle cx="12" cy="12" r="10" />
        <line x1="15" y1="9" x2="9" y2="15" />
        <line x1="9" y1="9" x2="15" y2="15" />
      </svg>
      {{ error }}
    </div>
  </div>
</template>

<script setup>
import { ref, h } from 'vue'
import { useReports } from '../composables/useReports'

const props = defineProps({
  scanId: {
    type: String,
    required: true,
  },
})

const emit = defineEmits(['exported', 'error'])

const {
  generateAndDownload,
  isGenerating,
  isBusy,
  error,
  REPORT_FORMATS,
} = useReports()

const activeFormat = ref(null)

// Icon components
const FileTextIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('path', { d: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z' }),
  h('path', { d: 'M14 2v6h6' }),
  h('path', { d: 'M16 13H8' }),
  h('path', { d: 'M16 17H8' }),
  h('path', { d: 'M10 9H8' }),
])

const GlobeIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('circle', { cx: '12', cy: '12', r: '10' }),
  h('path', { d: 'M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z' }),
  h('path', { d: 'M2 12h20' }),
])

const CodeIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('polyline', { points: '16 18 22 12 16 6' }),
  h('polyline', { points: '8 6 2 12 8 18' }),
])

const TableIcon = () => h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
  h('rect', { x: '3', y: '3', width: '18', height: '18', rx: '2', ry: '2' }),
  h('line', { x1: '3', y1: '9', x2: '21', y2: '9' }),
  h('line', { x1: '3', y1: '15', x2: '21', y2: '15' }),
  h('line', { x1: '9', y1: '3', x2: '9', y2: '21' }),
  h('line', { x1: '15', y1: '3', x2: '15', y2: '21' }),
])

function getIcon(iconName) {
  const iconMap = {
    'file-text': FileTextIcon,
    'globe': GlobeIcon,
    'code': CodeIcon,
    'table': TableIcon,
  }
  return iconMap[iconName] || FileTextIcon
}

async function handleExport(format) {
  activeFormat.value = format

  try {
    const result = await generateAndDownload(props.scanId, format)
    emit('exported', { format, ...result })
  } catch (err) {
    emit('error', err.message)
  } finally {
    activeFormat.value = null
  }
}
</script>

<style scoped>
.report-export {
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 12px;
  padding: 1rem;
}

.export-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1rem;
}

.export-header h4 {
  color: #fff;
  font-size: 0.875rem;
  font-weight: 600;
  margin: 0;
}

.training-notice {
  font-size: 0.625rem;
  font-weight: 500;
  color: #f87171;
  background: rgba(239, 68, 68, 0.15);
  padding: 0.125rem 0.5rem;
  border-radius: 4px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.format-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 0.5rem;
}

@media (max-width: 480px) {
  .format-grid {
    grid-template-columns: 1fr;
  }
}

.format-button {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  padding: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
  text-align: left;
}

.format-button:hover:not(:disabled) {
  border-color: #3b82f6;
}

.format-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.format-button.generating {
  border-color: #3b82f6;
  background: rgba(59, 130, 246, 0.1);
}

.format-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  background: #2d3548;
  border-radius: 6px;
  flex-shrink: 0;
}

.format-icon svg {
  width: 1rem;
  height: 1rem;
  color: #94a3b8;
}

.format-button:hover:not(:disabled) .format-icon {
  background: rgba(59, 130, 246, 0.2);
}

.format-button:hover:not(:disabled) .format-icon svg {
  color: #60a5fa;
}

.format-info {
  flex: 1;
  min-width: 0;
}

.format-label {
  display: block;
  color: #fff;
  font-size: 0.875rem;
  font-weight: 500;
}

.format-desc {
  display: block;
  color: #64748b;
  font-size: 0.625rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.format-action {
  flex-shrink: 0;
}

.format-action svg {
  width: 1rem;
  height: 1rem;
  color: #64748b;
}

.format-button:hover:not(:disabled) .format-action svg {
  color: #3b82f6;
}

.spinner {
  animation: spin 1s linear infinite;
  color: #3b82f6 !important;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-message {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.75rem;
  padding: 0.5rem;
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.3);
  border-radius: 6px;
  font-size: 0.75rem;
  color: #f87171;
}

.error-message svg {
  width: 1rem;
  height: 1rem;
  flex-shrink: 0;
}
</style>
