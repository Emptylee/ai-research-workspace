import { useMemo } from 'react'
import { DefaultChatTransport, type UIMessage } from 'ai'

import { isStatusPart, type PipelineStatus } from '@/lib/citations'
import { env } from '@/lib/env'

// Status parts are transient pipeline progress (analyzing/searching/reading…).
// The AI SDK stores them on the assistant message as it streams, but the backend
// only accepts `text` and `data-citation` parts, so strip them before echoing
// the message history back on the next turn.
function withoutStatusParts(messages: UIMessage[]): UIMessage[] {
  return messages.map((message) => ({
    ...message,
    parts: message.parts.filter((part) => part.type !== 'data-status'),
  }))
}

async function consumeStatusStream(
  stream: ReadableStream<Uint8Array>,
  onStatus: (status: PipelineStatus) => void,
) {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) {
        break
      }

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) {
          continue
        }

        try {
          const parsed: unknown = JSON.parse(line.slice(6))
          if (isStatusPart(parsed)) {
            onStatus(parsed.data)
          }
        } catch {
          // Ignore malformed SSE payloads.
        }
      }
    }
  } finally {
    reader.releaseLock()
  }
}

export function useChatTransport(
  threadId: string,
  onStatus?: (status: PipelineStatus) => void,
) {
  return useMemo(
    () =>
      new DefaultChatTransport({
        api: `${env.apiBaseUrl}/chat/stream`,
        prepareSendMessagesRequest: ({ messages }) => ({
          body: { threadId, messages: withoutStatusParts(messages) },
        }),
        fetch: async (input, init) => {
          const response = await fetch(input, init)

          if (!response.ok || !response.body || !onStatus) {
            return response
          }

          const [clientStream, statusStream] = response.body.tee()
          void consumeStatusStream(statusStream, onStatus)

          return new Response(clientStream, {
            status: response.status,
            statusText: response.statusText,
            headers: response.headers,
          })
        },
      }),
    [threadId, onStatus],
  )
}
