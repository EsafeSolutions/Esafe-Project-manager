import type { SourceKind } from './types'
export function handoverEligibility(
  kind: SourceKind,
  classification: string,
  merged = false,
): string | null {
  if (kind === 'deal' && classification !== 'Won')
    return 'Only a deal in a status classified as Won can become a project.'
  if (kind === 'ticket' && merged)
    return 'Merged tickets cannot be escalated. Open the surviving ticket in Helpdesk.'
  if (kind === 'ticket' && !['Open', 'Paused'].includes(classification))
    return 'Reopen this ticket in Helpdesk before creating delivery work.'
  return null
}
export function customerError(
  mapped: string | null | undefined,
  chosen: string | null,
  required: boolean,
): string | null {
  if (required && !chosen)
    return 'Select an existing ERPNext customer before converting this source.'
  if (mapped && mapped !== chosen)
    return "The selected customer does not match the source's ERPNext customer mapping."
  return null
}
