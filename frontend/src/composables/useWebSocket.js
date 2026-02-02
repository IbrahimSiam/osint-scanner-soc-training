/**
 * OSINT Unified Scanner - WebSocket Composable
 * Manages WebSocket connections for real-time scan progress updates.
 */

import { ref, computed, onUnmounted } from 'vue'

// Get WebSocket URL from current location
function getWebSocketUrl(scanId) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.host
  return `${protocol}//${host}/ws/scan/${scanId}`
}

export function useWebSocket() {
  // Connection state
  const socket = ref(null)
  const isConnected = ref(false)
  const isConnecting = ref(false)
  const connectionError = ref(null)
  const lastMessage = ref(null)
  const currentScanId = ref(null)

  // Scan state (updated from WebSocket messages)
  const scanStatus = ref(null)
  const toolUpdates = ref([])

  // Message handlers
  const messageHandlers = ref({
    connected: [],
    scan_status: [],
    tool_started: [],
    tool_progress: [],
    tool_completed: [],
    scan_completed: [],
    scan_cancelled: [],
    error: [],
  })

  // Reconnection settings
  let reconnectAttempts = 0
  const maxReconnectAttempts = 5
  const reconnectDelay = 2000
  let reconnectTimeout = null

  /**
   * Connect to WebSocket for a specific scan.
   * @param {string} scanId - UUID of the scan
   * @returns {Promise<void>}
   */
  async function connect(scanId) {
    if (socket.value && isConnected.value) {
      // Already connected to this scan
      if (currentScanId.value === scanId) {
        return
      }
      // Disconnect from current scan first
      disconnect()
    }

    currentScanId.value = scanId
    isConnecting.value = true
    connectionError.value = null
    toolUpdates.value = []

    return new Promise((resolve, reject) => {
      try {
        const url = getWebSocketUrl(scanId)
        socket.value = new WebSocket(url)

        socket.value.onopen = () => {
          isConnected.value = true
          isConnecting.value = false
          reconnectAttempts = 0
          console.log(`WebSocket connected for scan ${scanId}`)
          resolve()
        }

        socket.value.onclose = (event) => {
          isConnected.value = false
          isConnecting.value = false
          console.log(`WebSocket closed: ${event.code} - ${event.reason}`)

          // Attempt reconnection if not a clean close
          if (event.code !== 1000 && event.code !== 4000) {
            attemptReconnect(scanId)
          }
        }

        socket.value.onerror = (error) => {
          console.error('WebSocket error:', error)
          connectionError.value = 'Connection failed'
          isConnecting.value = false
          reject(error)
        }

        socket.value.onmessage = (event) => {
          try {
            const message = JSON.parse(event.data)
            handleMessage(message)
          } catch (e) {
            console.error('Failed to parse WebSocket message:', e)
          }
        }

      } catch (error) {
        isConnecting.value = false
        connectionError.value = error.message
        reject(error)
      }
    })
  }

  /**
   * Disconnect from WebSocket.
   */
  function disconnect() {
    if (reconnectTimeout) {
      clearTimeout(reconnectTimeout)
      reconnectTimeout = null
    }

    if (socket.value) {
      socket.value.close(1000, 'Client disconnect')
      socket.value = null
    }

    isConnected.value = false
    isConnecting.value = false
    currentScanId.value = null
    scanStatus.value = null
    toolUpdates.value = []
  }

  /**
   * Attempt to reconnect after connection loss.
   */
  function attemptReconnect(scanId) {
    if (reconnectAttempts >= maxReconnectAttempts) {
      connectionError.value = 'Max reconnection attempts reached'
      return
    }

    reconnectAttempts++
    console.log(`Attempting reconnection ${reconnectAttempts}/${maxReconnectAttempts}...`)

    reconnectTimeout = setTimeout(() => {
      connect(scanId).catch(() => {
        // Reconnection failed, will try again
      })
    }, reconnectDelay * reconnectAttempts)
  }

  /**
   * Handle incoming WebSocket message.
   */
  function handleMessage(message) {
    lastMessage.value = message
    const { type, data } = message

    // Update internal state based on message type
    switch (type) {
      case 'connected':
        // Connection confirmed
        break

      case 'scan_status':
        scanStatus.value = data
        break

      case 'tool_started':
        toolUpdates.value.push({
          type: 'started',
          tool: message.tool,
          timestamp: message.timestamp,
        })
        break

      case 'tool_progress':
        // Update or add progress for tool
        const progressIndex = toolUpdates.value.findIndex(
          u => u.tool === message.tool && u.type === 'progress'
        )
        const progressUpdate = {
          type: 'progress',
          tool: message.tool,
          percent: message.percent,
          message: message.message,
          timestamp: message.timestamp,
        }
        if (progressIndex !== -1) {
          toolUpdates.value[progressIndex] = progressUpdate
        } else {
          toolUpdates.value.push(progressUpdate)
        }
        break

      case 'tool_completed':
        toolUpdates.value.push({
          type: 'completed',
          tool: message.tool,
          status: message.status,
          resultCount: message.result_count,
          durationSeconds: message.duration_seconds,
          errorMessage: message.error_message,
          timestamp: message.timestamp,
        })
        break

      case 'scan_completed':
        scanStatus.value = {
          ...scanStatus.value,
          status: message.status,
          totalFindings: message.total_findings,
          toolsCompleted: message.tools_completed,
          toolsFailed: message.tools_failed,
          durationSeconds: message.duration_seconds,
        }
        break

      case 'scan_cancelled':
        scanStatus.value = data
        break

      case 'error':
        connectionError.value = message.message
        break
    }

    // Call registered handlers
    const handlers = messageHandlers.value[type] || []
    handlers.forEach(handler => {
      try {
        handler(message)
      } catch (e) {
        console.error(`Handler error for ${type}:`, e)
      }
    })
  }

  /**
   * Send a message through WebSocket.
   * @param {Object} message - Message to send
   */
  function send(message) {
    if (!socket.value || !isConnected.value) {
      console.warn('WebSocket not connected')
      return false
    }

    try {
      socket.value.send(JSON.stringify(message))
      return true
    } catch (e) {
      console.error('Failed to send WebSocket message:', e)
      return false
    }
  }

  /**
   * Request scan cancellation via WebSocket.
   */
  function cancelScan() {
    return send({ type: 'cancel' })
  }

  /**
   * Request current status via WebSocket.
   */
  function requestStatus() {
    return send({ type: 'status' })
  }

  /**
   * Register a handler for a specific message type.
   * @param {string} type - Message type
   * @param {Function} handler - Handler function
   * @returns {Function} Unregister function
   */
  function onMessage(type, handler) {
    if (!messageHandlers.value[type]) {
      messageHandlers.value[type] = []
    }
    messageHandlers.value[type].push(handler)

    // Return unregister function
    return () => {
      const handlers = messageHandlers.value[type]
      const index = handlers.indexOf(handler)
      if (index !== -1) {
        handlers.splice(index, 1)
      }
    }
  }

  // Computed: connection state
  const connectionState = computed(() => {
    if (isConnecting.value) return 'connecting'
    if (isConnected.value) return 'connected'
    if (connectionError.value) return 'error'
    return 'disconnected'
  })

  // Computed: latest tool states
  const latestToolStates = computed(() => {
    const states = {}
    for (const update of toolUpdates.value) {
      if (!states[update.tool] || update.type === 'completed') {
        states[update.tool] = update
      }
    }
    return states
  })

  // Cleanup on unmount
  onUnmounted(() => {
    disconnect()
  })

  return {
    // State
    isConnected,
    isConnecting,
    connectionError,
    connectionState,
    currentScanId,
    lastMessage,
    scanStatus,
    toolUpdates,
    latestToolStates,

    // Methods
    connect,
    disconnect,
    send,
    cancelScan,
    requestStatus,
    onMessage,
  }
}
