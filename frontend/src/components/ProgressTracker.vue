<template>
  <div class="progress-tracker">
    <div class="tracker-header">
      <div class="header-left">
        <h3>Scan Progress</h3>
        <span class="scan-status" :class="scanStatus?.status">
          {{ formatStatus(scanStatus?.status) }}
        </span>
      </div>
      <div class="header-right">
        <span class="connection-status" :class="connectionState">
          <span class="status-dot"></span>
          {{ connectionState }}
        </span>
      </div>
    </div>

    <!-- Overall Progress -->
    <div class="overall-progress">
      <div class="progress-info">
        <span>Overall Progress</span>
        <span class="progress-percent">{{ overallProgress }}%</span>
      </div>
      <div class="progress-bar-container">
        <div class="progress-bar" :style="{ width: overallProgress + '%' }"></div>
      </div>
      <div class="progress-stats">
        <span>{{ completedTools }} of {{ totalTools }} tools completed</span>
        <span v-if="elapsedTime">{{ elapsedTime }}</span>
      </div>
    </div>

    <!-- Tool Progress List -->
    <div class="tools-progress">
      <div
        v-for="tool in toolsWithProgress"
        :key="tool.name"
        class="tool-progress-item"
        :class="tool.state"
      >
        <div class="tool-header">
          <div class="tool-info">
            <span class="tool-icon" :class="tool.state">
              <svg v-if="tool.state === 'completed'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M20 6 9 17l-5-5" />
              </svg>
              <svg v-else-if="tool.state === 'failed' || tool.state === 'timeout'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="10" />
                <path d="m15 9-6 6" />
                <path d="m9 9 6 6" />
              </svg>
              <svg v-else-if="tool.state === 'running'" class="spinner-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M21 12a9 9 0 1 1-6.219-8.56" />
              </svg>
              <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="10" />
                <path d="M12 6v6l4 2" />
              </svg>
            </span>
            <span class="tool-name">{{ tool.displayName }}</span>
          </div>
          <span class="tool-status-text">{{ getToolStatusText(tool) }}</span>
        </div>

        <!-- Tool Progress Bar (for running tools) -->
        <div v-if="tool.state === 'running'" class="tool-progress-bar-container">
          <div class="tool-progress-bar indeterminate"></div>
        </div>

        <!-- Tool Result Stats (for completed tools) -->
        <div v-if="tool.state === 'completed' || tool.state === 'failed' || tool.state === 'timeout'" class="tool-stats">
          <span v-if="tool.resultCount !== undefined" class="stat">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <path d="M14 2v6h6" />
            </svg>
            {{ tool.resultCount }} findings
          </span>
          <span v-if="tool.duration" class="stat">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10" />
              <path d="M12 6v6l4 2" />
            </svg>
            {{ tool.duration }}s
          </span>
        </div>

        <!-- Error Message -->
        <div v-if="tool.error" class="tool-error">
          {{ tool.error }}
        </div>
      </div>
    </div>

    <!-- Actions -->
    <div v-if="isRunning" class="tracker-actions">
      <button @click="handleCancel" class="cancel-button" :disabled="isCancelling">
        <svg v-if="!isCancelling" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <rect x="3" y="3" width="18" height="18" rx="2" />
          <rect x="9" y="9" width="6" height="6" />
        </svg>
        <span v-else class="spinner"></span>
        {{ isCancelling ? 'Cancelling...' : 'Cancel Scan' }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useWebSocket } from '../composables/useWebSocket'

const props = defineProps({
  scanId: {
    type: String,
    required: true,
  },
  scan: {
    type: Object,
    default: null,
  },
})

const emit = defineEmits(['updated', 'completed', 'cancelled', 'error'])

const {
  connect,
  disconnect,
  connectionState,
  scanStatus,
  toolUpdates,
  cancelScan,
  onMessage,
} = useWebSocket()

// Local state
const isCancelling = ref(false)
const startTime = ref(null)
const elapsedSeconds = ref(0)
let elapsedTimer = null

// Tool name mapping
const toolDisplayNames = {
  theharvester: 'theHarvester',
  sherlock: 'Sherlock',
  holehe: 'Holehe',
  spiderfoot: 'SpiderFoot',
  social_analyzer: 'Social Analyzer',
}

// Computed: tools with progress info
const toolsWithProgress = computed(() => {
  const tools = props.scan?.tools || scanStatus.value?.tools || []

  return tools.map(tool => {
    const updates = toolUpdates.value.filter(u => u.tool === tool.tool)
    const latestUpdate = updates[updates.length - 1]

    return {
      name: tool.tool,
      displayName: toolDisplayNames[tool.tool] || tool.tool,
      state: tool.status || 'queued',
      resultCount: tool.result_count,
      duration: tool.duration_seconds,
      error: tool.error_message,
      progress: latestUpdate?.type === 'progress' ? latestUpdate.percent : null,
    }
  })
})

// Computed: overall progress
const overallProgress = computed(() => {
  const tools = toolsWithProgress.value
  if (tools.length === 0) return 0

  const completed = tools.filter(t =>
    ['completed', 'failed', 'timeout'].includes(t.state)
  ).length

  return Math.round((completed / tools.length) * 100)
})

// Computed: completed tools count
const completedTools = computed(() => {
  return toolsWithProgress.value.filter(t =>
    ['completed', 'failed', 'timeout'].includes(t.state)
  ).length
})

// Computed: total tools count
const totalTools = computed(() => toolsWithProgress.value.length)

// Computed: is scan running
const isRunning = computed(() => {
  const status = scanStatus.value?.status || props.scan?.status
  return status === 'running' || status === 'pending'
})

// Computed: elapsed time string
const elapsedTime = computed(() => {
  if (elapsedSeconds.value < 60) {
    return `${elapsedSeconds.value}s`
  }
  const mins = Math.floor(elapsedSeconds.value / 60)
  const secs = elapsedSeconds.value % 60
  return `${mins}m ${secs}s`
})

// Format status for display
function formatStatus(status) {
  const statusMap = {
    pending: 'Starting...',
    running: 'Scanning',
    completed: 'Complete',
    partial: 'Partial',
    failed: 'Failed',
    cancelled: 'Cancelled',
  }
  return statusMap[status] || status || 'Unknown'
}

// Get tool status text
function getToolStatusText(tool) {
  switch (tool.state) {
    case 'queued':
      return 'Waiting...'
    case 'running':
      return 'Running...'
    case 'completed':
      return 'Done'
    case 'failed':
      return 'Failed'
    case 'timeout':
      return 'Timeout'
    default:
      return tool.state
  }
}

// Handle cancel click
async function handleCancel() {
  isCancelling.value = true
  const sent = cancelScan()
  if (!sent) {
    emit('error', 'Failed to send cancel request')
    isCancelling.value = false
  }
}

// Start elapsed time counter
function startElapsedTimer() {
  startTime.value = Date.now()
  elapsedTimer = setInterval(() => {
    elapsedSeconds.value = Math.floor((Date.now() - startTime.value) / 1000)
  }, 1000)
}

// Stop elapsed time counter
function stopElapsedTimer() {
  if (elapsedTimer) {
    clearInterval(elapsedTimer)
    elapsedTimer = null
  }
}

// Connect to WebSocket when mounted
onMounted(async () => {
  if (props.scanId) {
    try {
      await connect(props.scanId)
      if (isRunning.value) {
        startElapsedTimer()
      }
    } catch (err) {
      emit('error', `Failed to connect: ${err.message}`)
    }
  }

  // Register message handlers
  onMessage('scan_completed', (msg) => {
    stopElapsedTimer()
    emit('completed', msg)
  })

  onMessage('scan_cancelled', (msg) => {
    stopElapsedTimer()
    isCancelling.value = false
    emit('cancelled', msg)
  })

  onMessage('tool_completed', (msg) => {
    emit('updated', msg)
  })

  onMessage('error', (msg) => {
    emit('error', msg.message)
  })
})

// Watch for scan changes
watch(() => props.scanId, async (newId, oldId) => {
  if (newId !== oldId) {
    disconnect()
    stopElapsedTimer()
    elapsedSeconds.value = 0

    if (newId) {
      await connect(newId)
      if (isRunning.value) {
        startElapsedTimer()
      }
    }
  }
})

// Watch for scan completion
watch(isRunning, (running) => {
  if (running) {
    startElapsedTimer()
  } else {
    stopElapsedTimer()
  }
})

// Cleanup on unmount
onUnmounted(() => {
  disconnect()
  stopElapsedTimer()
})
</script>

<style scoped>
.progress-tracker {
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 16px;
  padding: 1.5rem;
}

.tracker-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1.5rem;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.tracker-header h3 {
  color: #fff;
  font-size: 1rem;
  font-weight: 600;
  margin: 0;
}

.scan-status {
  font-size: 0.625rem;
  font-weight: 600;
  padding: 0.25rem 0.5rem;
  border-radius: 9999px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.scan-status.pending {
  background: rgba(251, 191, 36, 0.2);
  color: #fbbf24;
}

.scan-status.running {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.scan-status.completed {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.scan-status.partial {
  background: rgba(251, 146, 60, 0.2);
  color: #fb923c;
}

.scan-status.failed {
  background: rgba(239, 68, 68, 0.2);
  color: #f87171;
}

.scan-status.cancelled {
  background: rgba(107, 114, 128, 0.2);
  color: #9ca3af;
}

.connection-status {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.75rem;
  color: #64748b;
  text-transform: capitalize;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #64748b;
}

.connection-status.connected .status-dot {
  background: #4ade80;
}

.connection-status.connecting .status-dot {
  background: #fbbf24;
  animation: pulse 1s infinite;
}

.connection-status.error .status-dot {
  background: #f87171;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

/* Overall Progress */
.overall-progress {
  margin-bottom: 1.5rem;
}

.progress-info {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.5rem;
  font-size: 0.875rem;
}

.progress-info span:first-child {
  color: #94a3b8;
}

.progress-percent {
  color: #fff;
  font-weight: 600;
}

.progress-bar-container {
  height: 8px;
  background: #0f1219;
  border-radius: 4px;
  overflow: hidden;
}

.progress-bar {
  height: 100%;
  background: linear-gradient(90deg, #3b82f6, #60a5fa);
  border-radius: 4px;
  transition: width 0.3s ease;
}

.progress-stats {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 0.5rem;
  font-size: 0.75rem;
  color: #64748b;
}

/* Tools Progress */
.tools-progress {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.tool-progress-item {
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  padding: 0.75rem;
  transition: border-color 0.2s;
}

.tool-progress-item.running {
  border-color: rgba(59, 130, 246, 0.5);
}

.tool-progress-item.completed {
  border-color: rgba(34, 197, 94, 0.3);
}

.tool-progress-item.failed,
.tool-progress-item.timeout {
  border-color: rgba(239, 68, 68, 0.3);
}

.tool-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.tool-info {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.tool-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 1.25rem;
  height: 1.25rem;
  color: #64748b;
}

.tool-icon svg {
  width: 100%;
  height: 100%;
}

.tool-icon.completed {
  color: #4ade80;
}

.tool-icon.running {
  color: #60a5fa;
}

.tool-icon.failed,
.tool-icon.timeout {
  color: #f87171;
}

.spinner-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.tool-name {
  color: #fff;
  font-weight: 500;
  font-size: 0.875rem;
}

.tool-status-text {
  font-size: 0.75rem;
  color: #64748b;
}

.tool-progress-item.running .tool-status-text {
  color: #60a5fa;
}

.tool-progress-item.completed .tool-status-text {
  color: #4ade80;
}

.tool-progress-item.failed .tool-status-text,
.tool-progress-item.timeout .tool-status-text {
  color: #f87171;
}

/* Tool Progress Bar */
.tool-progress-bar-container {
  height: 3px;
  background: #2d3548;
  border-radius: 2px;
  margin-top: 0.5rem;
  overflow: hidden;
}

.tool-progress-bar {
  height: 100%;
  background: #3b82f6;
  border-radius: 2px;
}

.tool-progress-bar.indeterminate {
  width: 30%;
  animation: indeterminate 1.5s infinite;
}

@keyframes indeterminate {
  0% { transform: translateX(-100%); }
  100% { transform: translateX(400%); }
}

/* Tool Stats */
.tool-stats {
  display: flex;
  gap: 1rem;
  margin-top: 0.5rem;
}

.stat {
  display: flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.75rem;
  color: #64748b;
}

.stat svg {
  width: 0.75rem;
  height: 0.75rem;
}

.tool-error {
  margin-top: 0.5rem;
  font-size: 0.75rem;
  color: #f87171;
}

/* Actions */
.tracker-actions {
  margin-top: 1.5rem;
}

.cancel-button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  width: 100%;
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.3);
  border-radius: 8px;
  color: #f87171;
  padding: 0.75rem;
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.cancel-button:hover:not(:disabled) {
  background: rgba(239, 68, 68, 0.2);
}

.cancel-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.cancel-button svg {
  width: 1rem;
  height: 1rem;
}

.cancel-button .spinner {
  width: 1rem;
  height: 1rem;
  border: 2px solid rgba(248, 113, 113, 0.3);
  border-top-color: #f87171;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
</style>
