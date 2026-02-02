<template>
  <div class="scan-form-container">
    <div class="form-card">
      <div class="form-header">
        <h2>Start OSINT Scan</h2>
        <p class="training-notice">TRAINING USE ONLY</p>
      </div>

      <form @submit.prevent="handleSubmit" class="scan-form">
        <!-- Target Input -->
        <div class="form-group">
          <label for="target">Target</label>
          <div class="input-with-badge">
            <input
              id="target"
              v-model="target"
              type="text"
              placeholder="email@example.com, example.com, or username"
              :disabled="isScanning"
              @input="onTargetChange"
            />
            <span v-if="detectedType" class="type-badge" :class="detectedType">
              {{ detectedType }}
            </span>
          </div>
          <p v-if="targetError" class="error-text">{{ targetError }}</p>
        </div>

        <!-- Target Type Override -->
        <div class="form-group">
          <label>Target Type</label>
          <div class="type-buttons">
            <button
              v-for="type in targetTypes"
              :key="type.value"
              type="button"
              class="type-button"
              :class="{ active: selectedType === type.value }"
              :disabled="isScanning"
              @click="selectedType = type.value"
            >
              <component :is="type.icon" class="icon" />
              {{ type.label }}
            </button>
          </div>
        </div>

        <!-- Tool Selection -->
        <div class="form-group">
          <label>OSINT Tools <span class="hint">(Select 1-5)</span></label>

          <!-- Free Tools Section -->
          <div class="tools-section free-section">
            <div class="tools-section-header">
              <span class="section-badge free">FREE</span>
              <span class="section-title">Open Source Tools</span>
            </div>
            <div class="tools-grid">
              <label
                v-for="tool in freeTools"
                :key="tool.value"
                class="tool-checkbox"
                :class="{ selected: selectedTools.includes(tool.value), disabled: !isToolCompatible(tool) }"
              >
                <input
                  type="checkbox"
                  :value="tool.value"
                  v-model="selectedTools"
                  :disabled="isScanning || !isToolCompatible(tool)"
                />
                <div class="tool-info">
                  <div class="tool-header-row">
                    <span class="tool-name">{{ tool.label }}</span>
                    <span class="works-with" :class="{ compatible: isToolCompatible(tool), incompatible: selectedType && !isToolCompatible(tool) }">
                      {{ tool.worksWith }}
                    </span>
                  </div>
                  <span class="tool-desc">{{ tool.description }}</span>
                  <!-- Incompatible notice -->
                  <div v-if="selectedType && !isToolCompatible(tool)" class="incompatible-notice">
                    Not available for {{ selectedType }} scans
                  </div>
                </div>
              </label>
            </div>
          </div>

          <!-- Premium Tools Section -->
          <div class="tools-section premium-section">
            <div class="tools-section-header">
              <span class="section-badge premium">PREMIUM</span>
              <span class="section-title">API-Powered Tools</span>
            </div>
            <!-- Empty state when no premium tools -->
            <div v-if="premiumTools.length === 0" class="premium-empty">
              <span class="empty-text">Coming Soon</span>
              <span class="empty-hint">Premium API integrations will be added here</span>
            </div>
            <!-- Premium tools list -->
            <div v-else class="tools-grid">
              <label
                v-for="tool in premiumTools"
                :key="tool.value"
                class="tool-checkbox premium"
                :class="{ selected: selectedTools.includes(tool.value), disabled: !isToolCompatible(tool) }"
              >
                <input
                  type="checkbox"
                  :value="tool.value"
                  v-model="selectedTools"
                  :disabled="isScanning || !isToolCompatible(tool)"
                />
                <div class="tool-info">
                  <div class="tool-name-row">
                    <span class="tool-name">{{ tool.label }}</span>
                    <span v-if="tool.requiresKey" class="api-badge">API Key</span>
                  </div>
                  <span class="tool-desc">{{ tool.description }}</span>
                  <div class="tool-targets">
                    <span
                      v-for="t in tool.targets"
                      :key="t"
                      class="target-tag"
                      :class="{ compatible: t === selectedType }"
                    >
                      {{ t }}
                    </span>
                  </div>
                </div>
              </label>
            </div>
          </div>

          <p v-if="toolsError" class="error-text">{{ toolsError }}</p>
        </div>

        <!-- Submit Button -->
        <div class="form-actions">
          <button
            type="submit"
            class="submit-button"
            :disabled="!canSubmit || isScanning"
          >
            <template v-if="isScanning">
              <span class="spinner"></span>
              Scanning...
            </template>
            <template v-else>
              <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.35-4.35" />
              </svg>
              Start Scan
            </template>
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, h } from 'vue'
import { useScan } from '../composables/useScan'

const emit = defineEmits(['scanStarted', 'error'])

const { startScan, detectTargetType, isScanning } = useScan()

// Form state
const target = ref('')
const selectedType = ref('')
const selectedTools = ref([])
const detectedType = ref(null)
const targetError = ref('')
const toolsError = ref('')

// Target types
const targetTypes = [
  { value: 'email', label: 'Email', icon: 'MailIcon' },
  { value: 'domain', label: 'Domain', icon: 'GlobeIcon' },
  { value: 'username', label: 'Username', icon: 'UserIcon' },
]

// Simple icon components
const MailIcon = {
  render() {
    return h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
      h('rect', { x: '2', y: '4', width: '20', height: '16', rx: '2' }),
      h('path', { d: 'm22 6-10 7L2 6' }),
    ])
  }
}

const GlobeIcon = {
  render() {
    return h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
      h('circle', { cx: '12', cy: '12', r: '10' }),
      h('path', { d: 'M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z' }),
      h('path', { d: 'M2 12h20' }),
    ])
  }
}

const UserIcon = {
  render() {
    return h('svg', { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '2' }, [
      h('circle', { cx: '12', cy: '8', r: '4' }),
      h('path', { d: 'M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2' }),
    ])
  }
}

// Make icons available in template
targetTypes[0].icon = MailIcon
targetTypes[1].icon = GlobeIcon
targetTypes[2].icon = UserIcon

// Available tools with compatibility (MUST match backend TOOL_TARGET_MAPPING)
// Order: 1) Any target, 2) Email only, 3) Domain only, 4) Username only
const availableTools = [
  // FREE TOOLS - Ordered by target type compatibility

  // === ANY TARGET (most versatile first) ===
  {
    value: 'spiderfoot',
    label: 'SpiderFoot',
    description: 'Deep OSINT scan - works with any target type (recommended for broad search)',
    targets: ['email', 'domain', 'username'],
    tier: 'free',
    worksWith: 'Any target ⭐',
  },

  // === EMAIL ONLY ===
  {
    value: 'holehe',
    label: 'Holehe',
    description: 'Check where a specific email is registered (120+ sites)',
    targets: ['email'],
    tier: 'free',
    worksWith: 'Email only',
  },
  {
    value: 'h8mail',
    label: 'h8mail',
    description: 'Email breach hunting - data leaks, passwords, related accounts',
    targets: ['email'],
    tier: 'free',
    worksWith: 'Email only',
  },

  // === DOMAIN ONLY ===
  {
    value: 'theharvester',
    label: 'theHarvester',
    description: 'Domain recon: discover emails, subdomains, IPs of a target domain',
    targets: ['domain'],
    tier: 'free',
    worksWith: 'Domain only',
  },
  {
    value: 'recon_ng',
    label: 'Recon-ng',
    description: 'Modular recon framework with multiple data sources',
    targets: ['domain'],
    tier: 'free',
    worksWith: 'Domain only',
  },
  {
    value: 'photon',
    label: 'Photon',
    description: 'Fast crawler: extracts emails, URLs, subdomains, social links',
    targets: ['domain'],
    tier: 'free',
    worksWith: 'Domain only',
  },
  {
    value: 'amass',
    label: 'Amass',
    description: 'Advanced subdomain enumeration (OWASP)',
    targets: ['domain'],
    tier: 'free',
    worksWith: 'Domain only',
  },

  // === USERNAME ONLY ===
  {
    value: 'sherlock',
    label: 'Sherlock',
    description: 'Hunt usernames across 400+ social networks',
    targets: ['username'],
    tier: 'free',
    worksWith: 'Username only',
  },
  {
    value: 'social_analyzer',
    label: 'Social Analyzer',
    description: 'Find social media profiles for a username',
    targets: ['username'],
    tier: 'free',
    worksWith: 'Username only',
  },

  // PREMIUM TOOLS (placeholder for future paid API integrations)
  // Example: Shodan, Hunter.io, BuiltWith, etc.
]

// Computed: Free tools
const freeTools = computed(() => availableTools.filter(t => t.tier === 'free'))

// Computed: Premium tools
const premiumTools = computed(() => availableTools.filter(t => t.tier === 'premium'))

// Watch target input for auto-detection
function onTargetChange() {
  detectedType.value = detectTargetType(target.value)
  if (detectedType.value && !selectedType.value) {
    selectedType.value = detectedType.value
  }
}

// Check tool compatibility with selected type
function isToolCompatible(tool) {
  if (!selectedType.value) return true
  return tool.targets.includes(selectedType.value)
}

// Filter selected tools when type changes
watch(selectedType, (newType) => {
  if (newType) {
    selectedTools.value = selectedTools.value.filter(toolValue => {
      const tool = availableTools.find(t => t.value === toolValue)
      return tool && tool.targets.includes(newType)
    })
  }
})

// Computed validation
const canSubmit = computed(() => {
  return (
    target.value.trim() &&
    selectedType.value &&
    selectedTools.value.length >= 1 &&
    selectedTools.value.length <= 5
  )
})

// Form submission
async function handleSubmit() {
  targetError.value = ''
  toolsError.value = ''

  // Validate target
  if (!target.value.trim()) {
    targetError.value = 'Target is required'
    return
  }

  // Validate type
  if (!selectedType.value) {
    targetError.value = 'Please select a target type'
    return
  }

  // Validate tools
  if (selectedTools.value.length === 0) {
    toolsError.value = 'Select at least one tool'
    return
  }

  if (selectedTools.value.length > 5) {
    toolsError.value = 'Maximum 5 tools allowed'
    return
  }

  try {
    const scan = await startScan({
      target: target.value.trim(),
      targetType: selectedType.value,
      tools: selectedTools.value,
    })

    emit('scanStarted', scan)

    // Reset form
    target.value = ''
    selectedType.value = ''
    selectedTools.value = []
    detectedType.value = null
  } catch (err) {
    emit('error', err.message)
  }
}
</script>

<style scoped>
.scan-form-container {
  width: 100%;
  max-width: 600px;
  margin: 0 auto;
}

.form-card {
  background: #1a1f2e;
  border: 1px solid #2d3548;
  border-radius: 16px;
  padding: 2rem;
}

.form-header {
  margin-bottom: 1.5rem;
  text-align: center;
}

.form-header h2 {
  color: #fff;
  font-size: 1.5rem;
  font-weight: 600;
  margin-bottom: 0.5rem;
}

.training-notice {
  display: inline-block;
  background: rgba(239, 68, 68, 0.2);
  color: #f87171;
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.25rem 0.75rem;
  border-radius: 9999px;
  letter-spacing: 0.05em;
}

.form-group {
  margin-bottom: 1.5rem;
}

.form-group label {
  display: block;
  color: #94a3b8;
  font-size: 0.875rem;
  font-weight: 500;
  margin-bottom: 0.5rem;
}

.hint {
  color: #64748b;
  font-weight: 400;
}

.input-with-badge {
  position: relative;
}

.input-with-badge input {
  width: 100%;
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  color: #fff;
  padding: 0.75rem 1rem;
  padding-right: 5rem;
  font-size: 1rem;
  transition: border-color 0.2s;
}

.input-with-badge input:focus {
  outline: none;
  border-color: #3b82f6;
}

.input-with-badge input:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.type-badge {
  position: absolute;
  right: 0.75rem;
  top: 50%;
  transform: translateY(-50%);
  font-size: 0.75rem;
  font-weight: 500;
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

.type-buttons {
  display: flex;
  gap: 0.5rem;
}

.type-button {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  color: #94a3b8;
  padding: 0.75rem;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.2s;
}

.type-button:hover:not(:disabled) {
  border-color: #3b82f6;
  color: #fff;
}

.type-button.active {
  background: rgba(59, 130, 246, 0.15);
  border-color: #3b82f6;
  color: #60a5fa;
}

.type-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.type-button .icon {
  width: 1rem;
  height: 1rem;
}

/* Tools Sections */
.tools-section {
  border: 1px solid #2d3548;
  border-radius: 10px;
  padding: 0.75rem;
  margin-bottom: 0.75rem;
}

.tools-section.free-section {
  border-color: rgba(34, 197, 94, 0.3);
  background: rgba(34, 197, 94, 0.03);
}

.tools-section.premium-section {
  border-color: rgba(251, 191, 36, 0.3);
  background: rgba(251, 191, 36, 0.03);
}

.tools-section-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}

.section-badge {
  font-size: 0.625rem;
  font-weight: 700;
  padding: 0.2rem 0.5rem;
  border-radius: 4px;
  letter-spacing: 0.05em;
}

.section-badge.free {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.section-badge.premium {
  background: rgba(251, 191, 36, 0.2);
  color: #fbbf24;
}

.section-title {
  font-size: 0.75rem;
  color: #94a3b8;
  font-weight: 500;
}

/* Premium empty state */
.premium-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 1.25rem;
  text-align: center;
}

.premium-empty .empty-text {
  color: #fbbf24;
  font-size: 0.875rem;
  font-weight: 600;
  margin-bottom: 0.25rem;
}

.premium-empty .empty-hint {
  color: #64748b;
  font-size: 0.7rem;
}

.tools-grid {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.tool-checkbox {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  background: #0f1219;
  border: 1px solid #2d3548;
  border-radius: 8px;
  padding: 0.75rem;
  cursor: pointer;
  transition: all 0.2s;
}

.tool-checkbox:hover:not(.disabled) {
  border-color: #3b82f6;
}

.tool-checkbox.selected {
  background: rgba(59, 130, 246, 0.1);
  border-color: #3b82f6;
}

.tool-checkbox.premium.selected {
  background: rgba(251, 191, 36, 0.1);
  border-color: #fbbf24;
}

.tool-checkbox.premium:hover:not(.disabled) {
  border-color: #fbbf24;
}

.tool-checkbox.disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.tool-checkbox input {
  margin-top: 0.25rem;
  accent-color: #3b82f6;
}

.tool-info {
  flex: 1;
}

.tool-header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.25rem;
}

.tool-name-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.25rem;
}

.tool-name {
  color: #fff;
  font-weight: 500;
}

.works-with {
  font-size: 0.625rem;
  font-weight: 500;
  padding: 0.2rem 0.5rem;
  background: #2d3548;
  color: #94a3b8;
  border-radius: 4px;
  white-space: nowrap;
}

.works-with.compatible {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.works-with.incompatible {
  background: rgba(239, 68, 68, 0.15);
  color: #f87171;
}

.api-badge {
  font-size: 0.5rem;
  font-weight: 600;
  padding: 0.125rem 0.375rem;
  background: rgba(251, 191, 36, 0.2);
  color: #fbbf24;
  border-radius: 4px;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}

.tool-desc {
  display: block;
  color: #64748b;
  font-size: 0.75rem;
  margin-bottom: 0.25rem;
}

.incompatible-notice {
  font-size: 0.65rem;
  color: #f87171;
  font-style: italic;
  margin-top: 0.25rem;
}

.tool-targets {
  display: flex;
  gap: 0.25rem;
}

.target-tag {
  font-size: 0.625rem;
  font-weight: 500;
  padding: 0.125rem 0.375rem;
  background: #2d3548;
  color: #94a3b8;
  border-radius: 4px;
  text-transform: capitalize;
}

.target-tag.compatible {
  background: rgba(34, 197, 94, 0.2);
  color: #4ade80;
}

.error-text {
  color: #f87171;
  font-size: 0.75rem;
  margin-top: 0.5rem;
}

.form-actions {
  margin-top: 2rem;
}

.submit-button {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  background: #3b82f6;
  border: none;
  border-radius: 8px;
  color: #fff;
  padding: 0.875rem 1.5rem;
  font-size: 1rem;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.2s;
}

.submit-button:hover:not(:disabled) {
  background: #2563eb;
}

.submit-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.submit-button .icon {
  width: 1.25rem;
  height: 1.25rem;
}

.spinner {
  width: 1rem;
  height: 1rem;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
