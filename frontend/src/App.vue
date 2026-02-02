<template>
  <div class="app">
    <!-- Header -->
    <header class="app-header">
      <div class="header-content">
        <div class="logo">
          <svg class="logo-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8" />
            <path d="m21 21-4.35-4.35" />
            <path d="M11 8v6" />
            <path d="M8 11h6" />
          </svg>
          <span class="logo-text">OSINT Scanner</span>
        </div>
        <div class="header-badge">
          <span class="training-badge">SOC TRAINING</span>
        </div>
      </div>
    </header>

    <!-- Main Content -->
    <main class="app-main">
      <div class="main-content">
        <!-- Top Row: Form + Recent Scans side by side -->
        <div class="top-row">
          <!-- Left Panel: Scan Form -->
          <div class="panel panel-form">
            <ScanForm @scanStarted="onScanStarted" @error="onError" />
          </div>

          <!-- Right Panel: Recent Scans (scrollable) -->
          <div class="panel panel-recent">
            <RecentScans @scanSelected="onScanSelected" />
          </div>
        </div>

        <!-- Bottom Row: Results & Details (full width) -->
        <div class="bottom-row" v-if="selectedScan">
          <!-- Progress Tracker (shown for running scans) -->
          <ProgressTracker
            v-if="selectedScan.status === 'pending' || selectedScan.status === 'running'"
            :scanId="selectedScan.scan_id"
            :scan="selectedScan"
            @updated="onProgressUpdated"
            @completed="onScanCompleted"
            @cancelled="onScanCancelled"
            @error="onError"
          />

          <!-- Results & Details Grid -->
          <div class="results-details-grid">
            <!-- Results View (shown for completed scans) -->
            <ResultsView
              v-if="selectedScan.status === 'completed' || selectedScan.status === 'partial'"
              :scanId="selectedScan.scan_id"
              @loaded="onResultsLoaded"
              @error="onError"
            />

            <!-- Scan Details (shown when a scan is selected) -->
            <div class="scan-details">
            <div class="details-header">
              <h3>Scan Details</h3>
              <button @click="selectedScan = null" class="close-button">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 6 6 18" />
                  <path d="m6 6 12 12" />
                </svg>
              </button>
            </div>

            <div class="details-content">
              <div class="detail-row">
                <span class="detail-label">Target</span>
                <span class="detail-value">{{ selectedScan.target }}</span>
              </div>
              <div class="detail-row">
                <span class="detail-label">Type</span>
                <span class="detail-value type-badge" :class="selectedScan.target_type">
                  {{ selectedScan.target_type }}
                </span>
              </div>
              <div class="detail-row">
                <span class="detail-label">Status</span>
                <span class="detail-value status-badge" :class="selectedScan.status">
                  {{ selectedScan.status }}
                </span>
              </div>
              <div class="detail-row">
                <span class="detail-label">Started</span>
                <span class="detail-value">{{ formatDateTime(selectedScan.created_at) }}</span>
              </div>
              <div v-if="selectedScan.completed_at" class="detail-row">
                <span class="detail-label">Completed</span>
                <span class="detail-value">{{ formatDateTime(selectedScan.completed_at) }}</span>
              </div>
              <div v-if="selectedScan.total_findings !== undefined" class="detail-row">
                <span class="detail-label">Findings</span>
                <span class="detail-value findings">{{ selectedScan.total_findings }}</span>
              </div>

              <!-- Tools Progress -->
              <div class="tools-section">
                <h4>Tools</h4>
                <div class="tools-list">
                  <div
                    v-for="tool in selectedScan.tools"
                    :key="tool.tool"
                    class="tool-item"
                    :class="tool.status"
                  >
                    <div class="tool-header">
                      <span class="tool-name">{{ formatToolName(tool.tool) }}</span>
                      <span class="tool-status">{{ tool.status }}</span>
                    </div>
                    <div v-if="tool.result_count !== undefined && tool.result_count !== null" class="tool-results">
                      {{ tool.result_count }} results
                    </div>
                    <div v-if="tool.duration_seconds" class="tool-duration">
                      {{ tool.duration_seconds }}s
                    </div>
                    <div v-if="tool.error_message" class="tool-error">
                      {{ tool.error_message }}
                    </div>
                    <!-- View Results Button for completed tools -->
                    <button
                      v-if="tool.status === 'completed' && tool.result_count > 0"
                      @click="viewToolResults(tool.tool)"
                      class="view-tool-results-btn"
                    >
                      View Results
                    </button>
                  </div>
                </div>
              </div>

              <!-- Cancel Button (for running scans) -->
              <div v-if="selectedScan.status === 'running' || selectedScan.status === 'pending'" class="details-actions">
                <button @click="cancelCurrentScan" class="cancel-button" :disabled="isCancelling">
                  {{ isCancelling ? 'Cancelling...' : 'Cancel Scan' }}
                </button>
              </div>

              <!-- Retry Button (for failed/cancelled scans) -->
              <div v-if="selectedScan.status === 'failed' || selectedScan.status === 'cancelled' || selectedScan.status === 'partial'" class="details-actions">
                <button @click="retryCurrentScan" class="retry-button" :disabled="isRetrying">
                  <svg v-if="!isRetrying" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
                    <path d="M21 3v5h-5" />
                  </svg>
                  {{ isRetrying ? 'Retrying...' : 'Retry Scan' }}
                </button>
              </div>

              <!-- View Logs Button -->
              <div class="details-actions logs-action">
                <button @click="loadScanLogs" class="logs-button" :disabled="isLoadingLogs">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                    <path d="M14 2v6h6" />
                    <path d="M16 13H8" />
                    <path d="M16 17H8" />
                    <path d="M10 9H8" />
                  </svg>
                  {{ isLoadingLogs ? 'Loading...' : 'View Logs' }}
                </button>
              </div>
            </div>
          </div>

          <!-- Logs Panel -->
          <div v-if="showLogs" class="logs-panel">
            <div class="logs-header">
              <h3>Scan Logs</h3>
              <button @click="closeLogs" class="close-button">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M18 6 6 18" />
                  <path d="m6 6 12 12" />
                </svg>
              </button>
            </div>
            <div class="logs-content">
              <div v-if="isLoadingLogs" class="logs-loading">
                Loading logs...
              </div>
              <div v-else-if="scanLogs.length === 0" class="logs-empty">
                No logs available
              </div>
              <div v-else class="logs-list">
                <div
                  v-for="(log, index) in scanLogs"
                  :key="index"
                  class="log-entry"
                  :class="log.level"
                >
                  <span class="log-time">{{ formatLogTime(log.timestamp) }}</span>
                  <span class="log-tool">{{ log.tool }}</span>
                  <span class="log-message">{{ log.message }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Tool Results Modal -->
          <div v-if="showToolResults" class="tool-results-modal">
            <div class="modal-overlay" @click="closeToolResults"></div>
            <div class="modal-content">
              <div class="modal-header">
                <h3>{{ formatToolName(toolResultsName) }} Results</h3>
                <button @click="closeToolResults" class="close-button">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6 6 18" />
                    <path d="m6 6 12 12" />
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                <div v-if="isLoadingToolResults" class="loading-results">
                  Loading results...
                </div>
                <div v-else-if="!toolResultsData" class="no-results">
                  No results available
                </div>
                <div v-else class="tool-results-content">
                  <!-- Formatted results for Holehe -->
                  <div v-if="toolResultsName === 'holehe' && Array.isArray(toolResultsData)" class="holehe-results">
                    <div class="results-summary">
                      <span class="found-count">{{ toolResultsData.filter(s => s.exists).length }} registered</span>
                      <span class="checked-count">{{ toolResultsData.length }} sites checked</span>
                    </div>
                    <div class="sites-list">
                      <div
                        v-for="site in toolResultsData"
                        :key="site.site || site.name"
                        class="site-item"
                        :class="{ found: site.exists, 'not-found': !site.exists }"
                      >
                        <span class="site-status">{{ site.exists ? '✓' : '✗' }}</span>
                        <span class="site-name">{{ site.site || site.name }}</span>
                        <span v-if="site.exists && site.emailrecovery" class="site-recovery">📧</span>
                        <span v-if="site.exists && site.phoneNumber" class="site-recovery">📱</span>
                      </div>
                    </div>
                  </div>
                  <!-- Formatted results for Sherlock -->
                  <div v-else-if="toolResultsName === 'sherlock' && toolResultsData" class="sherlock-results">
                    <div class="results-summary">
                      <span class="found-count">{{ (toolResultsData.sites || toolResultsData.results || []).length }} profiles found</span>
                    </div>
                    <div class="sites-list">
                      <div
                        v-for="site in (toolResultsData.sites || toolResultsData.results || [])"
                        :key="site.url || site.site"
                        class="site-item found"
                      >
                        <span class="site-status">✓</span>
                        <a :href="site.url" target="_blank" rel="noopener" class="site-link">
                          {{ site.site || site.name || site.url }}
                        </a>
                      </div>
                    </div>
                  </div>
                  <!-- Formatted results for h8mail (Email Breach Hunting) -->
                  <div v-else-if="toolResultsName === 'h8mail' && toolResultsData" class="h8mail-results">
                    <div class="results-summary">
                      <span class="found-count">{{ toolResultsData.summary?.total_findings || 0 }} findings</span>
                      <span class="breach-count" :class="{ danger: toolResultsData.breaches?.length > 0 }">
                        {{ toolResultsData.breaches?.length || 0 }} breaches
                      </span>
                      <span v-if="toolResultsData.leaked_passwords?.length" class="password-warning">
                        ⚠️ {{ toolResultsData.leaked_passwords.length }} leaked passwords
                      </span>
                    </div>
                    <!-- Breaches Found -->
                    <div v-if="toolResultsData.breaches?.length" class="h8mail-section danger-section">
                      <h4>🔓 Data Breaches Found</h4>
                      <div class="breach-list">
                        <div v-for="breach in toolResultsData.breaches" :key="breach.breach_name || breach.source" class="breach-item">
                          <span class="breach-name">{{ breach.breach_name || 'Unknown Breach' }}</span>
                          <span class="breach-source">via {{ breach.source || 'h8mail' }}</span>
                        </div>
                      </div>
                    </div>
                    <!-- Leaked Passwords Warning -->
                    <div v-if="toolResultsData.leaked_passwords?.length" class="h8mail-section critical-section">
                      <h4>⚠️ Leaked Credentials Detected</h4>
                      <p class="warning-text">
                        {{ toolResultsData.leaked_passwords.length }} credential(s) found in data breaches.
                        <br><strong>See raw JSON output for details.</strong>
                      </p>
                      <div class="credential-list">
                        <div v-for="cred in toolResultsData.leaked_passwords" :key="cred.breach_name" class="credential-item">
                          <span class="cred-breach">{{ cred.breach_name || 'Unknown' }}</span>
                          <span class="cred-status">Credential Exposed</span>
                        </div>
                      </div>
                    </div>
                    <!-- Related Emails -->
                    <div v-if="toolResultsData.related_emails?.length" class="h8mail-section">
                      <h4>📧 Related Emails Discovered</h4>
                      <div class="related-list">
                        <div v-for="email in toolResultsData.related_emails" :key="email" class="related-item">
                          {{ email }}
                        </div>
                      </div>
                    </div>
                    <!-- Sources Checked -->
                    <div v-if="toolResultsData.sources_checked?.length" class="h8mail-section">
                      <h4>Sources Checked ({{ toolResultsData.sources_checked.length }})</h4>
                      <div class="sources-list">
                        <span v-for="source in toolResultsData.sources_checked" :key="source" class="source-tag">
                          {{ source }}
                        </span>
                      </div>
                    </div>
                  </div>
                  <!-- Default JSON view for other tools -->
                  <pre v-else>{{ JSON.stringify(toolResultsData, null, 2) }}</pre>
                </div>
              </div>
            </div>
          </div>
          </div><!-- /results-details-grid -->
        </div><!-- /bottom-row -->
      </div>
    </main>

    <!-- Toast Notifications -->
    <div class="toast-container">
      <transition-group name="toast">
        <div
          v-for="toast in toasts"
          :key="toast.id"
          class="toast"
          :class="toast.type"
        >
          <span>{{ toast.message }}</span>
          <button @click="removeToast(toast.id)" class="toast-close">&times;</button>
        </div>
      </transition-group>
    </div>

    <!-- Footer -->
    <footer class="app-footer">
      <p>OSINT Unified Scanner - For authorized SOC team training only</p>
      <p class="version">v1.0.0</p>
    </footer>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import ScanForm from './components/ScanForm.vue'
import RecentScans from './components/RecentScans.vue'
import ProgressTracker from './components/ProgressTracker.vue'
import ResultsView from './components/ResultsView.vue'
import { useScan } from './composables/useScan'

const { cancelScan, getScanStatus, retryScan, getScanLogs } = useScan()

// Selected scan for details view
const selectedScan = ref(null)
const isCancelling = ref(false)
const isRetrying = ref(false)
const showLogs = ref(false)
const scanLogs = ref([])
const isLoadingLogs = ref(false)

// Toast notifications
const toasts = ref([])
let toastId = 0

// Handle scan started
function onScanStarted(scan) {
  selectedScan.value = scan
  showToast('Scan started successfully', 'success')

  // Poll for updates if running
  if (scan.status === 'pending' || scan.status === 'running') {
    pollScanStatus(scan.scan_id)
  }
}

// Handle scan selected from list
function onScanSelected(scan) {
  selectedScan.value = scan

  // Poll for updates if running
  if (scan.status === 'pending' || scan.status === 'running') {
    pollScanStatus(scan.scan_id)
  }
}

// Handle error
function onError(message) {
  showToast(message, 'error')
}

// Handle progress update from WebSocket
function onProgressUpdated(msg) {
  // Refresh scan status
  if (selectedScan.value?.scan_id) {
    getScanStatus(selectedScan.value.scan_id).then(scan => {
      selectedScan.value = scan
    }).catch(console.error)
  }
}

// Handle scan completed from WebSocket
function onScanCompleted(msg) {
  if (pollInterval) {
    clearInterval(pollInterval)
    pollInterval = null
  }
  // Refresh scan status
  if (selectedScan.value?.scan_id) {
    getScanStatus(selectedScan.value.scan_id).then(scan => {
      selectedScan.value = scan
      showToast(`Scan completed with ${scan.total_findings || 0} findings`, 'success')
    }).catch(console.error)
  }
}

// Handle scan cancelled from WebSocket
function onScanCancelled(msg) {
  if (pollInterval) {
    clearInterval(pollInterval)
    pollInterval = null
  }
  if (msg.data) {
    selectedScan.value = msg.data
  }
  showToast('Scan cancelled', 'info')
}

// Handle results loaded
function onResultsLoaded(results) {
  console.log('Results loaded:', results?.total_findings || 0, 'findings')
}

// Poll scan status for running scans
let pollInterval = null

async function pollScanStatus(scanId) {
  // Clear any existing poll
  if (pollInterval) {
    clearInterval(pollInterval)
  }

  pollInterval = setInterval(async () => {
    try {
      const scan = await getScanStatus(scanId)
      if (selectedScan.value?.scan_id === scanId) {
        selectedScan.value = scan
      }

      // Stop polling when scan is complete
      if (!['pending', 'running'].includes(scan.status)) {
        clearInterval(pollInterval)
        pollInterval = null

        if (scan.status === 'completed') {
          showToast(`Scan completed with ${scan.total_findings} findings`, 'success')
        } else if (scan.status === 'failed') {
          showToast('Scan failed', 'error')
        }
      }
    } catch (err) {
      console.error('Failed to poll scan status:', err)
    }
  }, 2000) // Poll every 2 seconds
}

// Cancel current scan
async function cancelCurrentScan() {
  if (!selectedScan.value) return

  isCancelling.value = true
  try {
    const cancelled = await cancelScan(selectedScan.value.scan_id)
    selectedScan.value = cancelled
    showToast('Scan cancelled', 'info')
  } catch (err) {
    showToast(`Failed to cancel: ${err.message}`, 'error')
  } finally {
    isCancelling.value = false
  }
}

// Retry failed scan
async function retryCurrentScan() {
  if (!selectedScan.value) return

  isRetrying.value = true
  try {
    const newScan = await retryScan(selectedScan.value.scan_id)
    selectedScan.value = newScan
    showToast('Scan restarted successfully', 'success')
    // Start polling for the new scan
    pollScanStatus(newScan.scan_id)
  } catch (err) {
    showToast(`Failed to retry: ${err.message}`, 'error')
  } finally {
    isRetrying.value = false
  }
}

// Load scan logs
async function loadScanLogs() {
  if (!selectedScan.value) return

  isLoadingLogs.value = true
  showLogs.value = true
  try {
    const response = await getScanLogs(selectedScan.value.scan_id)
    scanLogs.value = response.logs || []
  } catch (err) {
    showToast(`Failed to load logs: ${err.message}`, 'error')
    scanLogs.value = []
  } finally {
    isLoadingLogs.value = false
  }
}

// Close logs panel
function closeLogs() {
  showLogs.value = false
  scanLogs.value = []
}

// Tool results modal state
const showToolResults = ref(false)
const toolResultsData = ref(null)
const toolResultsName = ref('')
const isLoadingToolResults = ref(false)

// View results for a specific tool (even while scan is running)
async function viewToolResults(toolName) {
  if (!selectedScan.value) return

  isLoadingToolResults.value = true
  showToolResults.value = true
  toolResultsName.value = toolName

  try {
    const API_BASE = '/api'
    const response = await fetch(`${API_BASE}/scan/${selectedScan.value.scan_id}/results/${toolName}`)
    if (!response.ok) {
      throw new Error('Failed to fetch tool results')
    }
    const data = await response.json()
    toolResultsData.value = data.results
  } catch (err) {
    showToast(`Failed to load ${toolName} results: ${err.message}`, 'error')
    toolResultsData.value = null
  } finally {
    isLoadingToolResults.value = false
  }
}

// Close tool results modal
function closeToolResults() {
  showToolResults.value = false
  toolResultsData.value = null
  toolResultsName.value = ''
}

// Format tool name
function formatToolName(tool) {
  const names = {
    theharvester: 'theHarvester',
    sherlock: 'Sherlock',
    holehe: 'Holehe',
    spiderfoot: 'SpiderFoot',
    social_analyzer: 'Social Analyzer',
    recon_ng: 'Recon-ng',
    photon: 'Photon',
    amass: 'Amass',
    h8mail: 'h8mail',
  }
  return names[tool] || tool
}

// Format date time - Convert UTC to UAE timezone (Asia/Dubai)
function formatDateTime(timestamp) {
  if (!timestamp) return '-'
  // Backend stores UTC without 'Z' suffix, so we add it
  const utcTimestamp = timestamp.endsWith('Z') ? timestamp : timestamp + 'Z'
  return new Date(utcTimestamp).toLocaleString('en-AE', {
    timeZone: 'Asia/Dubai',
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true
  })
}

// Format log timestamp - Convert UTC to UAE timezone
function formatLogTime(timestamp) {
  if (!timestamp) return '--:--:--'
  // Backend stores UTC, add 'Z' if missing
  const utcTimestamp = timestamp.endsWith('Z') ? timestamp : timestamp + 'Z'
  return new Date(utcTimestamp).toLocaleTimeString('en-AE', {
    timeZone: 'Asia/Dubai',
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

// Toast helpers
function showToast(message, type = 'info') {
  const id = ++toastId
  toasts.value.push({ id, message, type })

  // Auto remove after 5 seconds
  setTimeout(() => {
    removeToast(id)
  }, 5000)
}

function removeToast(id) {
  const index = toasts.value.findIndex(t => t.id === id)
  if (index !== -1) {
    toasts.value.splice(index, 1)
  }
}
</script>

<style>
/* Global Styles */
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: #0a0e17;
  color: #e2e8f0;
  min-height: 100vh;
}

#app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
</style>

<style scoped>
.app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* Header */
.app-header {
  background: #0f1219;
  border-bottom: 1px solid #2d3548;
  padding: 1rem 2rem;
}

.header-content {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.logo {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.logo-icon {
  width: 2rem;
  height: 2rem;
  color: #3b82f6;
}

.logo-text {
  font-size: 1.25rem;
  font-weight: 700;
  color: #fff;
}

.training-badge {
  background: rgba(239, 68, 68, 0.2);
  color: #f87171;
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.375rem 0.75rem;
  border-radius: 9999px;
  letter-spacing: 0.1em;
}

/* Main Content */
.app-main {
  flex: 1;
  padding: 2rem;
}

.main-content {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 2rem;
}

/* Top Row: Form + Recent Scans side by side */
.top-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2rem;
  align-items: stretch;
}

@media (max-width: 1024px) {
  .top-row {
    grid-template-columns: 1fr;
  }
}

.panel {
  display: flex;
  flex-direction: column;
}

.panel-form {
  /* Form panel takes natural height */
}

.panel-recent {
  /* Recent scans panel matches form height */
  display: flex;
  flex-direction: column;
}

.panel-recent :deep(.recent-scans) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.panel-recent :deep(.scan-list) {
  flex: 1;
  overflow-y: auto;
  max-height: 420px;
  padding-right: 0.5rem;
}

/* Custom scrollbar for scan list */
.panel-recent :deep(.scan-list::-webkit-scrollbar) {
  width: 6px;
}

.panel-recent :deep(.scan-list::-webkit-scrollbar-track) {
  background: #0f1219;
  border-radius: 3px;
}

.panel-recent :deep(.scan-list::-webkit-scrollbar-thumb) {
  background: #3b82f6;
  border-radius: 3px;
}

.panel-recent :deep(.scan-list::-webkit-scrollbar-thumb:hover) {
  background: #2563eb;
}

/* Bottom Row: Results & Details full width */
.bottom-row {
  width: 100%;
}

.results-details-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2rem;
}

@media (max-width: 1024px) {
  .results-details-grid {
    grid-template-columns: 1fr;
  }
}

/* Scan Details */
.scan-details {
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 16px;
  padding: 1.5rem;
}

.details-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1rem;
}

.details-header h3 {
  color: #fff;
  font-size: 1rem;
  font-weight: 600;
}

.close-button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  background: transparent;
  border: none;
  color: #94a3b8;
  cursor: pointer;
  transition: color 0.2s;
}

.close-button:hover {
  color: #fff;
}

.close-button svg {
  width: 1rem;
  height: 1rem;
}

.details-content {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.detail-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.5rem 0;
  border-bottom: 1px solid #2d3548;
}

.detail-label {
  color: #64748b;
  font-size: 0.875rem;
}

.detail-value {
  color: #fff;
  font-size: 0.875rem;
  font-weight: 500;
}

.type-badge {
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  text-transform: capitalize;
}

.type-badge.email {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.type-badge.domain {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.type-badge.username {
  background: rgba(168, 85, 247, 0.2);
  color: #c084fc;
}

.status-badge {
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  text-transform: capitalize;
}

.status-badge.pending {
  background: rgba(251, 191, 36, 0.2);
  color: #fbbf24;
}

.status-badge.running {
  background: rgba(59, 130, 246, 0.2);
  color: #60a5fa;
}

.status-badge.completed {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.status-badge.partial {
  background: rgba(251, 146, 60, 0.2);
  color: #fb923c;
}

.status-badge.failed {
  background: rgba(239, 68, 68, 0.2);
  color: #f87171;
}

.status-badge.cancelled {
  background: rgba(107, 114, 128, 0.2);
  color: #9ca3af;
}

.detail-value.findings {
  font-size: 1rem;
  color: #4ade80;
}

/* Tools Section */
.tools-section {
  margin-top: 1rem;
}

.tools-section h4 {
  color: #94a3b8;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.75rem;
}

.tools-list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.tool-item {
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  padding: 0.75rem;
}

.tool-item.completed {
  border-color: rgba(34, 197, 94, 0.3);
}

.tool-item.running {
  border-color: rgba(59, 130, 246, 0.3);
}

.tool-item.failed,
.tool-item.timeout {
  border-color: rgba(239, 68, 68, 0.3);
}

.tool-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.25rem;
}

.tool-name {
  color: #fff;
  font-weight: 500;
  font-size: 0.875rem;
}

.tool-status {
  font-size: 0.625rem;
  font-weight: 600;
  text-transform: uppercase;
  color: #64748b;
}

.tool-item.completed .tool-status {
  color: #4ade80;
}

.tool-item.running .tool-status {
  color: #60a5fa;
}

.tool-item.failed .tool-status,
.tool-item.timeout .tool-status {
  color: #f87171;
}

.tool-results,
.tool-duration {
  font-size: 0.75rem;
  color: #64748b;
}

.tool-error {
  font-size: 0.75rem;
  color: #f87171;
  margin-top: 0.25rem;
}

/* View Tool Results Button */
.view-tool-results-btn {
  margin-top: 0.5rem;
  padding: 0.375rem 0.75rem;
  background: rgba(59, 130, 246, 0.2);
  border: 1px solid rgba(59, 130, 246, 0.3);
  border-radius: 6px;
  color: #60a5fa;
  font-size: 0.75rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.view-tool-results-btn:hover {
  background: rgba(59, 130, 246, 0.3);
  border-color: #3b82f6;
}

/* Tool Results Modal */
.tool-results-modal {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: center;
}

.modal-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.75);
}

.modal-content {
  position: relative;
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 16px;
  width: 90%;
  max-width: 800px;
  max-height: 80vh;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 1.5rem;
  border-bottom: 1px solid #2d3548;
}

.modal-header h3 {
  color: #fff;
  font-size: 1.125rem;
  font-weight: 600;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem;
}

.tool-results-content pre {
  background: #0f1219;
  border-radius: 8px;
  padding: 1rem;
  color: #94a3b8;
  font-size: 0.75rem;
  line-height: 1.5;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
}

.loading-results,
.no-results {
  text-align: center;
  padding: 2rem;
  color: #64748b;
}

/* Formatted Tool Results */
.holehe-results,
.sherlock-results {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.results-summary {
  display: flex;
  gap: 1rem;
  padding: 0.75rem;
  background: #0f1219;
  border-radius: 8px;
}

.found-count {
  color: #4ade80;
  font-weight: 600;
}

.checked-count {
  color: #94a3b8;
}

.sites-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 0.5rem;
  max-height: 400px;
  overflow-y: auto;
}

.site-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.75rem;
  background: #0f1219;
  border-radius: 6px;
  border-left: 3px solid transparent;
  font-size: 0.8125rem;
}

.site-item.found {
  border-left-color: #4ade80;
  background: rgba(34, 197, 94, 0.1);
}

.site-item.not-found {
  border-left-color: #64748b;
  opacity: 0.7;
}

.site-status {
  font-size: 0.875rem;
}

.site-item.found .site-status {
  color: #4ade80;
}

.site-item.not-found .site-status {
  color: #64748b;
}

.site-name {
  color: #e2e8f0;
  flex: 1;
}

.site-link {
  color: #60a5fa;
  text-decoration: none;
  flex: 1;
}

.site-link:hover {
  text-decoration: underline;
}

.site-recovery {
  font-size: 0.75rem;
}

/* h8mail Results Styles */
.h8mail-results {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.h8mail-results .results-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: center;
}

.h8mail-results .breach-count {
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 600;
  background: rgba(107, 114, 128, 0.2);
  color: #9ca3af;
}

.h8mail-results .breach-count.danger {
  background: rgba(239, 68, 68, 0.2);
  color: #f87171;
}

.h8mail-results .password-warning {
  background: rgba(251, 191, 36, 0.2);
  color: #fbbf24;
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 600;
}

.h8mail-section {
  background: #0f1219;
  border-radius: 8px;
  padding: 1rem;
}

.h8mail-section.danger-section {
  border-left: 3px solid #f87171;
}

.h8mail-section.critical-section {
  border-left: 3px solid #fbbf24;
  background: rgba(251, 191, 36, 0.05);
}

.h8mail-section h4 {
  color: #e2e8f0;
  font-size: 0.875rem;
  font-weight: 600;
  margin-bottom: 0.75rem;
}

.h8mail-section.danger-section h4 {
  color: #f87171;
}

.h8mail-section.critical-section h4 {
  color: #fbbf24;
}

.h8mail-section .warning-text {
  color: #94a3b8;
  font-size: 0.8125rem;
  margin-bottom: 0.75rem;
  line-height: 1.5;
}

.breach-list,
.credential-list {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.breach-item,
.credential-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.5rem 0.75rem;
  background: rgba(239, 68, 68, 0.1);
  border-radius: 6px;
  border-left: 3px solid #f87171;
}

.credential-item {
  background: rgba(251, 191, 36, 0.1);
  border-left-color: #fbbf24;
}

.breach-name,
.cred-breach {
  color: #e2e8f0;
  font-size: 0.8125rem;
  font-weight: 500;
}

.breach-source {
  color: #64748b;
  font-size: 0.75rem;
}

.cred-status {
  color: #fbbf24;
  font-size: 0.75rem;
  font-weight: 500;
}

.related-list {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.related-item {
  color: #60a5fa;
  font-size: 0.8125rem;
  padding: 0.375rem 0.5rem;
  background: rgba(59, 130, 246, 0.1);
  border-radius: 4px;
}

.sources-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}

.source-tag {
  color: #94a3b8;
  font-size: 0.75rem;
  padding: 0.25rem 0.5rem;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 4px;
}

/* Details Actions */
.details-actions {
  margin-top: 1rem;
}

.cancel-button {
  width: 100%;
  background: rgba(239, 68, 68, 0.2);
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
  background: rgba(239, 68, 68, 0.3);
}

.cancel-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Retry Button */
.retry-button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  width: 100%;
  background: rgba(59, 130, 246, 0.2);
  border: 1px solid rgba(59, 130, 246, 0.3);
  border-radius: 8px;
  color: #60a5fa;
  padding: 0.75rem;
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.retry-button:hover:not(:disabled) {
  background: rgba(59, 130, 246, 0.3);
}

.retry-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.retry-button svg {
  width: 1rem;
  height: 1rem;
}

/* Logs Button */
.logs-action {
  margin-top: 0.5rem;
}

.logs-button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  width: 100%;
  background: rgba(107, 114, 128, 0.2);
  border: 1px solid rgba(107, 114, 128, 0.3);
  border-radius: 8px;
  color: #9ca3af;
  padding: 0.75rem;
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.logs-button:hover:not(:disabled) {
  background: rgba(107, 114, 128, 0.3);
  color: #fff;
}

.logs-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.logs-button svg {
  width: 1rem;
  height: 1rem;
}

/* Logs Panel */
.logs-panel {
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 16px;
  padding: 1.5rem;
  grid-column: 1 / -1; /* Full width across grid */
}

.logs-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1rem;
}

.logs-header h3 {
  color: #fff;
  font-size: 1rem;
  font-weight: 600;
}

.logs-content {
  max-height: 400px;
  overflow-y: auto;
}

.logs-loading,
.logs-empty {
  text-align: center;
  padding: 2rem;
  color: #64748b;
}

.logs-list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
  font-size: 0.75rem;
}

.log-entry {
  display: flex;
  gap: 0.75rem;
  padding: 0.375rem 0.5rem;
  background: #0f1219;
  border-radius: 4px;
  border-left: 3px solid transparent;
}

.log-entry.info {
  border-left-color: #3b82f6;
}

.log-entry.warning {
  border-left-color: #fbbf24;
}

.log-entry.error {
  border-left-color: #ef4444;
}

.log-time {
  color: #64748b;
  flex-shrink: 0;
  width: 60px;
}

.log-tool {
  color: #a78bfa;
  flex-shrink: 0;
  min-width: 80px;
  font-weight: 500;
}

.log-message {
  color: #e2e8f0;
  word-break: break-word;
}

/* Toast Notifications */
.toast-container {
  position: fixed;
  bottom: 1.5rem;
  right: 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  z-index: 1000;
}

.toast {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  min-width: 250px;
  max-width: 400px;
}

.toast.success {
  border-color: rgba(34, 197, 94, 0.5);
  background: rgba(34, 197, 94, 0.1);
}

.toast.error {
  border-color: rgba(239, 68, 68, 0.5);
  background: rgba(239, 68, 68, 0.1);
}

.toast.info {
  border-color: rgba(59, 130, 246, 0.5);
  background: rgba(59, 130, 246, 0.1);
}

.toast-close {
  background: transparent;
  border: none;
  color: #64748b;
  font-size: 1.25rem;
  cursor: pointer;
  line-height: 1;
}

.toast-close:hover {
  color: #fff;
}

/* Toast Transitions */
.toast-enter-active,
.toast-leave-active {
  transition: all 0.3s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateX(100%);
}

/* Footer */
.app-footer {
  background: #0f1219;
  border-top: 1px solid #2d3548;
  padding: 1rem 2rem;
  text-align: center;
}

.app-footer p {
  color: #64748b;
  font-size: 0.75rem;
}

.app-footer .version {
  margin-top: 0.25rem;
  color: #475569;
}
</style>
