/**
 * OSINT Unified Scanner - Results Composable
 * Manages API calls for retrieving scan results.
 */

import { ref, computed } from 'vue'

const API_BASE = '/api'

// Shared state
const currentResults = ref(null)
const categoryCounts = ref({})
const isLoading = ref(false)
const error = ref(null)

export function useResults() {
  /**
   * Get aggregated results for a scan.
   * @param {string} scanId - UUID of the scan
   * @param {string} [category] - Optional category filter
   * @returns {Promise<Object>} Aggregated results
   */
  async function getResults(scanId, category = null) {
    isLoading.value = true
    error.value = null

    try {
      let url = `${API_BASE}/scan/${scanId}/results`
      if (category) {
        url += `?category=${category}`
      }

      const response = await fetch(url)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to get results')
      }

      const data = await response.json()
      currentResults.value = data

      // Update category counts
      if (data.categories) {
        categoryCounts.value = Object.fromEntries(
          Object.entries(data.categories).map(([cat, items]) => [cat, items.length])
        )
      }

      return data
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isLoading.value = false
    }
  }

  /**
   * Get raw results for a specific tool.
   * @param {string} scanId - UUID of the scan
   * @param {string} tool - Tool name
   * @returns {Promise<Object>} Raw tool results
   */
  async function getToolResults(scanId, tool) {
    isLoading.value = true
    error.value = null

    try {
      const response = await fetch(`${API_BASE}/scan/${scanId}/results/${tool}`)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to get tool results')
      }

      return await response.json()
    } catch (err) {
      error.value = err.message
      throw err
    } finally {
      isLoading.value = false
    }
  }

  /**
   * Get category counts for a scan.
   * @param {string} scanId - UUID of the scan
   * @returns {Promise<Object>} Category counts
   */
  async function getCategoryCounts(scanId) {
    try {
      const response = await fetch(`${API_BASE}/scan/${scanId}/results/categories`)

      if (!response.ok) {
        const errorData = await response.json()
        throw new Error(errorData.detail?.message || 'Failed to get categories')
      }

      const data = await response.json()
      categoryCounts.value = data.categories

      return data
    } catch (err) {
      error.value = err.message
      throw err
    }
  }

  /**
   * Clear current results.
   */
  function clearResults() {
    currentResults.value = null
    categoryCounts.value = {}
    error.value = null
  }

  // Computed: has results
  const hasResults = computed(() => {
    return currentResults.value?.total_findings > 0
  })

  // Computed: available categories (non-empty)
  const availableCategories = computed(() => {
    return Object.entries(categoryCounts.value)
      .filter(([, count]) => count > 0)
      .map(([category, count]) => ({ category, count }))
      .sort((a, b) => b.count - a.count)
  })

  // Computed: total findings
  const totalFindings = computed(() => {
    return currentResults.value?.total_findings || 0
  })

  // Category display names and icons
  const categoryInfo = {
    emails: {
      label: 'Emails',
      icon: 'mail',
      description: 'Email addresses found',
    },
    profiles: {
      label: 'Social Profiles',
      icon: 'user',
      description: 'Social media and website profiles',
    },
    domains: {
      label: 'Domains',
      icon: 'globe',
      description: 'Domain names and subdomains',
    },
    hosts: {
      label: 'Hosts',
      icon: 'server',
      description: 'Hostnames and servers',
    },
    ips: {
      label: 'IP Addresses',
      icon: 'hash',
      description: 'IP addresses discovered',
    },
    urls: {
      label: 'URLs',
      icon: 'link',
      description: 'Web URLs and endpoints',
    },
    usernames: {
      label: 'Usernames',
      icon: 'at-sign',
      description: 'Usernames across platforms',
    },
    other: {
      label: 'Other',
      icon: 'file',
      description: 'Other findings',
    },
  }

  /**
   * Get display info for a category.
   * @param {string} category - Category name
   * @returns {Object} Category display info
   */
  function getCategoryInfo(category) {
    return categoryInfo[category] || {
      label: category,
      icon: 'file',
      description: '',
    }
  }

  return {
    // State
    currentResults,
    categoryCounts,
    isLoading,
    error,

    // Computed
    hasResults,
    availableCategories,
    totalFindings,

    // Methods
    getResults,
    getToolResults,
    getCategoryCounts,
    clearResults,
    getCategoryInfo,
  }
}
