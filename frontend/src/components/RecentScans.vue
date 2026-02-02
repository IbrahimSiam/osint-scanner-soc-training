<template>
  <div class="recent-scans">
    <div class="section-header">
      <h3>Recent Scans</h3>
      <div class="header-actions">
        <button
          v-if="hasCompletedScans"
          @click="confirmClearHistory"
          :disabled="isLoading"
          class="clear-button"
          title="Clear all scan history"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 6h18" />
            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
            <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
          </svg>
        </button>
        <button @click="refreshScans" :disabled="isLoading" class="refresh-button">
          <svg
            class="refresh-icon"
            :class="{ spinning: isLoading }"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
          >
            <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
            <path d="M21 3v5h-5" />
          </svg>
        </button>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="isLoading && recentScans.length === 0" class="loading-state">
      <div class="skeleton-card" v-for="i in 3" :key="i">
        <div class="skeleton skeleton-line short"></div>
        <div class="skeleton skeleton-line medium"></div>
        <div class="skeleton skeleton-line long"></div>
      </div>
    </div>

    <!-- Empty State -->
    <div v-else-if="recentScans.length === 0" class="empty-state">
      <svg class="empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
        <path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2" />
        <path d="M9 5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v0a2 2 0 0 1-2 2h-2a2 2 0 0 1-2-2z" />
      </svg>
      <p>No scans yet</p>
      <span>Start a scan to see results here</span>
    </div>

    <!-- Scan List -->
    <div v-else class="scan-list">
      <div
        v-for="scan in recentScans"
        :key="scan.scan_id"
        class="scan-card"
        :class="{ active: scan.scan_id === currentScan?.scan_id }"
        @click="selectScan(scan)"
      >
        <div class="scan-header">
          <span class="scan-target" :title="scan.target">{{ truncateTarget(scan.target) }}</span>
          <div class="scan-header-actions">
            <span class="scan-status" :class="scan.status">{{ formatStatus(scan.status) }}</span>
            <button
              v-if="canDelete(scan)"
              @click.stop="confirmDeleteScan(scan)"
              class="delete-scan-button"
              title="Delete this scan"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 6L6 18" />
                <path d="M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>

        <div class="scan-meta">
          <span class="target-type" :class="scan.target_type">{{ scan.target_type }}</span>
          <span class="scan-time">{{ formatTime(scan.created_at) }}</span>
        </div>

        <div class="scan-tools">
          <span
            v-for="tool in scan.tools"
            :key="tool.tool"
            class="tool-badge"
            :class="tool.status"
            :title="`${tool.tool}: ${tool.status}`"
          >
            {{ getToolInitials(tool.tool) }}
          </span>
        </div>

        <!-- Progress bar for running scans -->
        <div v-if="scan.status === 'running' || scan.status === 'pending'" class="progress-bar">
          <div class="progress-fill" :style="{ width: getProgress(scan) + '%' }"></div>
        </div>

        <!-- Results count for completed scans -->
        <div v-if="scan.status === 'completed' || scan.status === 'partial'" class="scan-results">
          <svg class="results-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <path d="M14 2v6h6" />
            <path d="M16 13H8" />
            <path d="M16 17H8" />
            <path d="M10 9H8" />
          </svg>
          <span>{{ scan.total_findings || 0 }} findings</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, computed, ref } from 'vue'
import { useScan } from '../composables/useScan'

const emit = defineEmits(['scanSelected', 'scanDeleted'])

const { recentScans, currentScan, isLoading, listScans, deleteScan, clearHistory } = useScan()

// Confirmation state
const showDeleteConfirm = ref(false)
const scanToDelete = ref(null)

// Check if there are completed scans to clear
const hasCompletedScans = computed(() => {
  return recentScans.value.some(s =>
    ['completed', 'failed', 'cancelled', 'partial'].includes(s.status)
  )
})

// Check if a scan can be deleted
function canDelete(scan) {
  return ['completed', 'failed', 'cancelled', 'partial'].includes(scan.status)
}

// Load recent scans on mount
onMounted(async () => {
  try {
    await listScans({ limit: 10 })
  } catch (err) {
    console.error('Failed to load recent scans:', err)
  }
})

// Refresh scans list
async function refreshScans() {
  try {
    await listScans({ limit: 10 })
  } catch (err) {
    console.error('Failed to refresh scans:', err)
  }
}

// Select a scan
function selectScan(scan) {
  emit('scanSelected', scan)
}

// Confirm delete single scan
function confirmDeleteScan(scan) {
  if (confirm(`Delete scan for "${scan.target}"? This cannot be undone.`)) {
    handleDeleteScan(scan)
  }
}

// Delete a single scan
async function handleDeleteScan(scan) {
  try {
    await deleteScan(scan.scan_id)
    emit('scanDeleted', scan.scan_id)
  } catch (err) {
    console.error('Failed to delete scan:', err)
    alert('Failed to delete scan: ' + err.message)
  }
}

// Confirm clear all history
function confirmClearHistory() {
  if (confirm('Delete all scan history? Running scans will be preserved. This cannot be undone.')) {
    handleClearHistory()
  }
}

// Clear all scan history
async function handleClearHistory() {
  try {
    const result = await clearHistory()
    console.log(`Cleared ${result.deleted_count} scans`)
  } catch (err) {
    console.error('Failed to clear history:', err)
    alert('Failed to clear history: ' + err.message)
  }
}

// Format status for display
function formatStatus(status) {
  const statusMap = {
    pending: 'Pending',
    running: 'Running',
    completed: 'Done',
    partial: 'Partial',
    failed: 'Failed',
    cancelled: 'Cancelled',
  }
  return statusMap[status] || status
}

// Format timestamp - handles UTC timestamps from backend
function formatTime(timestamp) {
  if (!timestamp) return ''
  // Backend stores UTC without 'Z' suffix, so we add it
  const utcTimestamp = timestamp.endsWith('Z') ? timestamp : timestamp + 'Z'
  const date = new Date(utcTimestamp)
  const now = new Date()
  const diff = now - date

  // Less than 1 minute
  if (diff < 60000) return 'Just now'

  // Less than 1 hour
  if (diff < 3600000) {
    const mins = Math.floor(diff / 60000)
    return `${mins}m ago`
  }

  // Less than 24 hours
  if (diff < 86400000) {
    const hours = Math.floor(diff / 3600000)
    return `${hours}h ago`
  }

  // More than 24 hours - show date in UAE timezone
  return date.toLocaleDateString('en-AE', {
    timeZone: 'Asia/Dubai',
    month: 'short',
    day: 'numeric'
  })
}

// Truncate long targets
function truncateTarget(target) {
  if (target.length <= 25) return target
  return target.slice(0, 22) + '...'
}

// Get tool initials for badge
function getToolInitials(tool) {
  const initialsMap = {
    theharvester: 'TH',
    sherlock: 'SH',
    holehe: 'HO',
    spiderfoot: 'SF',
    social_analyzer: 'SA',
  }
  return initialsMap[tool] || tool.slice(0, 2).toUpperCase()
}

// Calculate scan progress
function getProgress(scan) {
  if (!scan.tools || scan.tools.length === 0) return 0
  const completed = scan.tools.filter(
    t => t.status === 'completed' || t.status === 'failed' || t.status === 'timeout'
  ).length
  return Math.round((completed / scan.tools.length) * 100)
}
</script>

<style scoped>
.recent-scans {
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 16px;
  padding: 1.5rem;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1rem;
}

.section-header h3 {
  color: #fff;
  font-size: 1rem;
  font-weight: 600;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.refresh-button,
.clear-button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  background: transparent;
  border: 1px solid #2d3548;
  border-radius: 6px;
  color: #94a3b8;
  cursor: pointer;
  transition: all 0.2s;
}

.refresh-button:hover:not(:disabled),
.clear-button:hover:not(:disabled) {
  border-color: #3b82f6;
  color: #fff;
}

.clear-button:hover:not(:disabled) {
  border-color: #ef4444;
  color: #f87171;
}

.refresh-button:disabled,
.clear-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.clear-button svg,
.refresh-button svg {
  width: 1rem;
  height: 1rem;
}

.refresh-icon {
  width: 1rem;
  height: 1rem;
}

.refresh-icon.spinning {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* Loading State */
.loading-state {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.skeleton-card {
  background: #0f1219;
  border-radius: 8px;
  padding: 1rem;
}

.skeleton {
  background: linear-gradient(90deg, #2d3548 25%, #3d4558 50%, #2d3548 75%);
  background-size: 200% 100%;
  animation: shimmer 1.5s infinite;
  border-radius: 4px;
  height: 0.75rem;
  margin-bottom: 0.5rem;
}

.skeleton.short {
  width: 40%;
}

.skeleton.medium {
  width: 60%;
}

.skeleton.long {
  width: 80%;
}

@keyframes shimmer {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}

/* Empty State */
.empty-state {
  text-align: center;
  padding: 2rem;
  color: #64748b;
}

.empty-icon {
  width: 3rem;
  height: 3rem;
  margin-bottom: 0.75rem;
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

/* Scan List */
.scan-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.scan-card {
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  padding: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
}

.scan-card:hover {
  border-color: #3b82f6;
}

.scan-card.active {
  background: rgba(59, 130, 246, 0.1);
  border-color: #3b82f6;
}

.scan-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.5rem;
}

.scan-target {
  color: #fff;
  font-weight: 500;
  font-size: 0.875rem;
}

.scan-header-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.delete-scan-button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 1.25rem;
  height: 1.25rem;
  padding: 0;
  background: transparent;
  border: none;
  color: #64748b;
  cursor: pointer;
  transition: all 0.2s;
  opacity: 0;
  border-radius: 4px;
}

.scan-card:hover .delete-scan-button {
  opacity: 1;
}

.delete-scan-button:hover {
  color: #f87171;
  background: rgba(239, 68, 68, 0.1);
}

.delete-scan-button svg {
  width: 0.875rem;
  height: 0.875rem;
}

.scan-status {
  font-size: 0.625rem;
  font-weight: 600;
  padding: 0.125rem 0.5rem;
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

.scan-meta {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.5rem;
}

.target-type {
  font-size: 0.625rem;
  font-weight: 500;
  padding: 0.125rem 0.375rem;
  border-radius: 4px;
  text-transform: capitalize;
}

.target-type.email {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.target-type.domain {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.target-type.username {
  background: rgba(168, 85, 247, 0.2);
  color: #c084fc;
}

.scan-time {
  color: #64748b;
  font-size: 0.75rem;
}

.scan-tools {
  display: flex;
  gap: 0.25rem;
  margin-bottom: 0.5rem;
}

.tool-badge {
  font-size: 0.625rem;
  font-weight: 600;
  padding: 0.125rem 0.375rem;
  background: #2d3548;
  color: #94a3b8;
  border-radius: 4px;
}

.tool-badge.completed {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.tool-badge.running {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.tool-badge.failed,
.tool-badge.timeout {
  background: rgba(239, 68, 68, 0.2);
  color: #f87171;
}

.progress-bar {
  height: 3px;
  background: #2d3548;
  border-radius: 2px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: #3b82f6;
  transition: width 0.3s ease;
}

.scan-results {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  color: #94a3b8;
  font-size: 0.75rem;
}

.results-icon {
  width: 0.875rem;
  height: 0.875rem;
}
</style>
