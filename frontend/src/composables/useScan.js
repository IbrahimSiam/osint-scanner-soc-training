/**
 * OSINT Unified Scanner - Scan Composable
 * Manages scan API calls (start, status, list, cancel).
 */

import { ref, computed } from 'vue'

const API_BASE = '/api'

// Shared state
const currentScan = ref(null)
const recentScans = ref([])
const isLoading = ref(false)
const error = ref(null)

export function useScan() {
  /**
   * Start a new OSINT scan.
   * @param {Object} params - Scan parameters
   * @param {string} params.target - Email, domain, or username to scan
   * @param {string} params.targetType - 'email', 'domain', or 'username'
   * @param {string[]} params.tools - Array of tool names to use
   * @param {Object} [params.options] - Tool-specific options
   * @returns {Promise<Object>} Scan response with scan_id
   */
  async function startScan({ target, targetType, tools, options = {} }) {
    isLoading.value = true
    error.value = null

    try {
      const response = await fetch(`${API_BASE}/scan`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          target,
          target_type: targetType,
          tools,
          options,
        }),
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to start scan')
      }

      const scan = await response.json()
      currentScan.value = scan

      // Add to recent scans
      recentScans.value = [scan, ...recentScans.value.filter(s => s.scan_id !== scan.scan_id)]

      return scan
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isLoading.value = false
    }
  }

  /**
   * Get scan status by ID.
   * @param {string} scanId - UUID of the scan
   * @returns {Promise<Object>} Scan response
   */
  async function getScanStatus(scanId) {
    try {
      const response = await fetch(`${API_BASE}/scan/${scanId}`)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to get scan status')
      }

      const scan = await response.json()

      // Update current scan if it matches
      if (currentScan.value?.scan_id === scanId) {
        currentScan.value = scan
      }

      // Update in recent scans list
      const index = recentScans.value.findIndex(s => s.scan_id === scanId)
      if (index !== -1) {
        recentScans.value[index] = scan
      }

      return scan
    } catch (err) {
      error.value = err.message
      throw err
    }
  }

  /**
   * Cancel a running scan.
   * @param {string} scanId - UUID of the scan to cancel
   * @returns {Promise<Object>} Updated scan response
   */
  async function cancelScan(scanId) {
    try {
      const response = await fetch(`${API_BASE}/scan/${scanId}`, {
        method: 'DELETE',
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to cancel scan')
      }

      const scan = await response.json()

      // Update current scan if it matches
      if (currentScan.value?.scan_id === scanId) {
        currentScan.value = scan
      }

      // Update in recent scans list
      const index = recentScans.value.findIndex(s => s.scan_id === scanId)
      if (index !== -1) {
        recentScans.value[index] = scan
      }

      return scan
    } catch (err) {
      error.value = err.message
      throw err
    }
  }

  /**
   * List recent scans with optional status filter.
   * @param {Object} [params] - Query parameters
   * @param {string} [params.status] - Filter by status
   * @param {number} [params.limit] - Max number of scans (default: 20)
   * @returns {Promise<Object[]>} Array of scan responses
   */
  async function listScans({ status, limit = 20 } = {}) {
    isLoading.value = true
    error.value = null

    try {
      const params = new URLSearchParams()
      if (status) params.append('status', status)
      if (limit) params.append('limit', limit.toString())

      const url = `${API_BASE}/scans${params.toString() ? '?' + params.toString() : ''}`
      const response = await fetch(url)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to list scans')
      }

      const data = await response.json()
      recentScans.value = data.scans

      return data.scans
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isLoading.value = false
    }
  }

  /**
   * Detect target type from input.
   * @param {string} target - Input string
   * @returns {string|null} Detected type or null
   */
  function detectTargetType(target) {
    if (!target) return null

    // Email regex
    const emailRegex = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/
    if (emailRegex.test(target)) return 'email'

    // Domain regex (simple check)
    const domainRegex = /^[a-zA-Z0-9][a-zA-Z0-9-]*\.[a-zA-Z]{2,}$/
    if (domainRegex.test(target)) return 'domain'

    // Username (alphanumeric, underscores, hyphens)
    const usernameRegex = /^[a-zA-Z0-9_-]{3,30}$/
    if (usernameRegex.test(target)) return 'username'

    return null
  }

  // Computed properties
  const isScanning = computed(() => {
    return currentScan.value?.status === 'running' || currentScan.value?.status === 'pending'
  })

  const scanProgress = computed(() => {
    if (!currentScan.value?.tools) return 0

    const completed = currentScan.value.tools.filter(
      t => t.status === 'completed' || t.status === 'failed' || t.status === 'timeout'
    ).length

    return Math.round((completed / currentScan.value.tools.length) * 100)
  })

  /**
   * Retry a failed or cancelled scan.
   * @param {string} scanId - UUID of the scan to retry
   * @returns {Promise<Object>} New scan response
   */
  async function retryScan(scanId) {
    isLoading.value = true
    error.value = null

    try {
      const response = await fetch(`${API_BASE}/scan/${scanId}/retry`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to retry scan')
      }

      const scan = await response.json()
      currentScan.value = scan

      // Add to recent scans
      recentScans.value = [scan, ...recentScans.value.filter(s => s.scan_id !== scan.scan_id)]

      return scan
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isLoading.value = false
    }
  }

  /**
   * Get logs for a scan.
   * @param {string} scanId - UUID of the scan
   * @returns {Promise<Object>} Logs response
   */
  async function getScanLogs(scanId) {
    try {
      const response = await fetch(`${API_BASE}/scan/${scanId}/logs`)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to get scan logs')
      }

      return await response.json()
    } catch (err) {
      error.value = err.message
      throw err
    }
  }

  /**
   * Permanently delete a scan and its data.
   * @param {string} scanId - UUID of the scan to delete
   * @returns {Promise<Object>} Delete response
   */
  async function deleteScan(scanId) {
    try {
      const response = await fetch(`${API_BASE}/scan/${scanId}/delete`, {
        method: 'DELETE',
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to delete scan')
      }

      const result = await response.json()

      // Clear current scan if it was deleted
      if (currentScan.value?.scan_id === scanId) {
        currentScan.value = null
      }

      // Remove from recent scans list
      recentScans.value = recentScans.value.filter(s => s.scan_id !== scanId)

      return result
    } catch (err) {
      error.value = err.message
      throw err
    }
  }

  /**
   * Clear all scan history (completed/failed/cancelled scans).
   * @returns {Promise<Object>} Clear response with deleted count
   */
  async function clearHistory() {
    isLoading.value = true
    error.value = null

    try {
      const response = await fetch(`${API_BASE}/scans/history`, {
        method: 'DELETE',
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to clear history')
      }

      const result = await response.json()

      // Keep only running/pending scans in the list
      recentScans.value = recentScans.value.filter(
        s => s.status === 'running' || s.status === 'pending'
      )

      // Clear current scan if it was deleted
      if (currentScan.value && !['running', 'pending'].includes(currentScan.value.status)) {
        currentScan.value = null
      }

      return result
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isLoading.value = false
    }
  }

  return {
    // State
    currentScan,
    recentScans,
    isLoading,
    error,

    // Computed
    isScanning,
    scanProgress,

    // Methods
    startScan,
    getScanStatus,
    cancelScan,
    listScans,
    detectTargetType,
    retryScan,
    getScanLogs,
    deleteScan,
    clearHistory,
  }
}
