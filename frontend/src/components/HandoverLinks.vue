<script setup lang="ts">
import { ref, watch } from 'vue'
import { Link2, ArrowUpRight } from '@lucide/vue'
import { integrationApi } from '../integrationApi'
import { isPreview } from '../api'
import type { HandoverLink } from '../types'
const props = defineProps<{ targetType: 'Project' | 'Task'; name: string }>(),
  links = ref<HandoverLink[]>([]),
  error = ref('')
async function load() {
  error.value = ''
  try {
    links.value = await integrationApi.targetLinks(props.targetType, props.name)
  } catch {
    links.value = []
    error.value = 'Source links could not be loaded.'
  }
}
watch(() => [props.targetType, props.name], load, { immediate: true })
</script>
<template>
  <section
    v-if="links.length || error"
    class="handover-links"
    aria-label="Linked sales and support records"
  >
    <h3><Link2 :size="17" />Sales and support links</h3>
    <p v-if="error" class="muted small">
      {{ error }} <button type="button" class="text-button" @click="load">Retry</button>
    </p>
    <div v-for="link in links" :key="`${link.kind}:${link.source_name}`" class="handover-link-row">
      <div>
        <router-link
          :to="{ path: '/integrations', query: { kind: link.kind, source: link.source_name } }"
          >{{ link.kind === 'deal' ? 'CRM deal' : 'Helpdesk ticket' }} ·
          {{ link.source_name }}</router-link
        ><small>{{ link.source_status }} → {{ link.title }} · {{ link.status }}</small>
      </div>
      <a
        v-if="!isPreview"
        :href="`/app/${link.kind === 'deal' ? 'crm-deal' : 'hd-ticket'}/${encodeURIComponent(link.source_name)}`"
        target="_blank"
        rel="noopener"
        aria-label="Open linked source in Frappe Desk"
        ><ArrowUpRight :size="16"
      /></a>
    </div>
  </section>
</template>
