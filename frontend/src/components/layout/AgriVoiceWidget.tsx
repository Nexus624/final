import { useEffect } from 'react'
import { createElement } from 'react'

const AGRIVOICE_AGENT_ID = 'agent_2701m9n965kqe8nvw0f2safa4yfk'
const WIDGET_SCRIPT_URL = 'https://unpkg.com/@elevenlabs/convai-widget-embed'

/**
 * Browser voice entry point for AgriVoice. This uses the visitor's microphone
 * and speaker; it does not place a telephone call to a mobile number.
 */
export function AgriVoiceWidget() {
  useEffect(() => {
    const existing = document.querySelector<HTMLScriptElement>(
      `script[src="${WIDGET_SCRIPT_URL}"]`,
    )
    if (existing) return

    const script = document.createElement('script')
    script.src = WIDGET_SCRIPT_URL
    script.async = true
    document.body.appendChild(script)
  }, [])

  return createElement('elevenlabs-convai', {
    'agent-id': AGRIVOICE_AGENT_ID,
    'action-text': 'Talk to AgriVoice',
    'start-call-text': 'Start voice chat',
    'end-call-text': 'End conversation',
    'expand-text': 'Open AgriVoice',
    'collapse-text': 'Minimize',
    'avatar-orb-color-1': '#245b3a',
    'avatar-orb-color-2': '#b7d9a8',
    variant: 'compact',
    style: {
      position: 'fixed',
      right: '1rem',
      bottom: '1rem',
      zIndex: 1000,
    },
  })
}
