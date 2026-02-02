/**
 * OSINT Unified Scanner - Reports Composable
 * Manages API calls for report generation and download.
 */

import { ref, computed } from 'vue'

const API_BASE = '/api'

// Available formats
const REPORT_FORMATS = [
  {
    value: 'pdf',
    label: 'PDF',
    icon: 'file-text',
    description: 'Print-ready report with styling',
    mimeType: 'application/pdf',
  },
  {
    value: 'html',
    label: 'HTML',
    icon: 'globe',
    description: 'Web-viewable report',
    mimeType: 'text/html',
  },
  {
    value: 'json',
    label: 'JSON',
    icon: 'code',
    description: 'Raw data export for processing',
    mimeType: 'application/json',
  },
  {
    value: 'csv',
    label: 'CSV',
    icon: 'table',
    description: 'Spreadsheet-compatible export',
    mimeType: 'text/csv',
  },
]

// Shared state
const isGenerating = ref(false)
const isDownloading = ref(false)
const error = ref(null)
const availableFormats = ref([])

export function useReports() {
  /**
   * Generate a report for a scan.
   * @param {string} scanId - UUID of the scan
   * @param {string} format - Report format (json, html, pdf, csv)
   * @returns {Promise<Object>} Generation response with download URL
   */
  async function generateReport(scanId, format) {
    isGenerating.value = true
    error.value = null

    try {
      const response = await fetch(`${API_BASE}/report/${scanId}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ format }),
      })

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to generate report')
      }

      return await response.json()
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isGenerating.value = false
    }
  }

  /**
   * Download a report.
   * @param {string} scanId - UUID of the scan
   * @param {string} format - Report format
   */
  async function downloadReport(scanId, format) {
    isDownloading.value = true
    error.value = null

    try {
      const response = await fetch(`${API_BASE}/report/${scanId}/${format}`)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to download report')
      }

      // Get filename from Content-Disposition header or generate one
      const contentDisposition = response.headers.get('Content-Disposition')
      let filename = `osint_report_${scanId}.${format}`

      if (contentDisposition) {
        const match = contentDisposition.match(/filename="?([^";\n]+)"?/)
        if (match) {
          filename = match[1]
        }
      }

      // Create blob and download
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(url)

      return { success: true, filename }
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isDownloading.value = false
    }
  }

  /**
   * Generate and download a report in one step.
   * @param {string} scanId - UUID of the scan
   * @param {string} format - Report format
   */
  async function generateAndDownload(scanId, format) {
    // First generate
    await generateReport(scanId, format)
    // Then download
    return await downloadReport(scanId, format)
  }

  /**
   * Get available formats for a scan.
   * @param {string} scanId - UUID of the scan
   * @returns {Promise<Object>} Available formats info
   */
  async function getAvailableFormats(scanId) {
    try {
      const response = await fetch(`${API_BASE}/report/${scanId}/formats`)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to get formats')
      }

      const data = await response.json()
      availableFormats.value = data.available_formats

      return data
    } catch (err) {
      error.value = err.message
      throw err
    }
  }

  /**
   * Get format info by value.
   * @param {string} format - Format value
   * @returns {Object} Format info
   */
  function getFormatInfo(format) {
    return REPORT_FORMATS.find(f => f.value === format) || {
      value: format,
      label: format.toUpperCase(),
      icon: 'file',
      description: '',
    }
  }

  // Computed: all formats with generation status
  const allFormats = computed(() => {
    return REPORT_FORMATS.map(format => ({
      ...format,
      isAvailable: availableFormats.value.includes(format.value),
    }))
  })

  // Computed: is busy
  const isBusy = computed(() => isGenerating.value || isDownloading.value)

  return {
    // State
    isGenerating,
    isDownloading,
    isBusy,
    error,
    availableFormats,

    // Constants
    REPORT_FORMATS,

    // Computed
    allFormats,

    // Methods
    generateReport,
    downloadReport,
    generateAndDownload,
    getAvailableFormats,
    getFormatInfo,
  }
}
