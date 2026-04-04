import { useState, useRef, useEffect } from 'react'
import MessageList from '../components/MessageList.tsx'
import ChatInput from '../components/ChatInput.tsx'
import { sendMessage, type ChatMessage } from '../services/chatService'

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const handleSendMessage = async (userMessage: string) => {
    setError(null)

    const newUserMessage: ChatMessage = {
      type: 'message',
      role: 'user',
      content: userMessage,
    }

    setMessages((prev) => [...prev, newUserMessage])
    setIsLoading(true)

    try {
      const response = await sendMessage(userMessage)

      const toolMessages: ChatMessage[] = (response.steps || []).map((step) => ({
        type: 'tool_call',
        tool: step.tool,
        input: step.input,
        output: step.output,
        service: response.meta?.service ?? null,
      }))

      const assistantMessage: ChatMessage = {
        type: 'message',
        role: 'assistant',
        content: response.reply,
        meta: response.meta,
      }
      setMessages((prev) => [...prev, ...toolMessages, assistantMessage])
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to send message'
      setError(errorMessage)
      setMessages((prev) =>
        prev.concat({
          type: 'message',
          role: 'assistant',
          content: `Error: ${errorMessage}`,
        }),
      )
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="flex flex-col h-full bg-white rounded-lg border border-slate-200 overflow-hidden">
      <div className="border-b border-slate-200 p-4 bg-linear-to-r from-sky-50 to-blue-50">
        <h1 className="text-xl font-semibold text-slate-900">DevOps Chat</h1>
        <p className="text-sm text-slate-600 mt-1">Ask me about your infrastructure</p>
      </div>

      {error && (
        <div className="mx-4 mt-4 p-3 rounded-lg bg-red-50 border border-red-200">
          <p className="text-sm text-red-700">{error}</p>
        </div>
      )}

      <MessageList messages={messages} isLoading={isLoading} />

      <div ref={messagesEndRef} />

      <ChatInput onSend={handleSendMessage} isLoading={isLoading} />
    </div>
  )
}
