const API_BASE_URL = 'http://localhost:8000'

export interface ToolCallStep {
  type: 'tool_call'
  tool: string
  input: Record<string, unknown>
  output: string
  service?: 'jenkins' | 'aws' | 'kubernetes' | null
}

export interface ChatMeta {
  source: 'system' | 'tool' | 'llm'
  service: 'jenkins' | 'aws' | 'kubernetes' | null
}

export type ChatMessage =
  | {
      type: 'message'
      role: 'user' | 'assistant'
      content: string
      meta?: ChatMeta
    }
  | ToolCallStep

export interface ChatResponse {
  reply: string
  steps: ToolCallStep[]
  meta: ChatMeta
}

export async function sendMessage(message: string): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ message }),
  })

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    throw new Error(
      errorData.reply || `API error: ${response.status} ${response.statusText}`,
    )
  }

  return response.json()
}
