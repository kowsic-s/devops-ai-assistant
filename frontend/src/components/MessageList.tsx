import type { ChatMessage } from '../services/chatService'
import ToolCallCard from './ToolCallCard.tsx'

interface MessageListProps {
  messages: ChatMessage[]
  isLoading: boolean
}

export default function MessageList({ messages, isLoading }: MessageListProps) {
  const prettyService = (service?: 'jenkins' | 'aws' | 'kubernetes' | null) => {
    if (!service) return null
    if (service === 'aws') return 'AWS'
    if (service === 'jenkins') return 'Jenkins'
    return 'Kubernetes'
  }

  return (
    <div className="flex-1 overflow-y-auto space-y-4 p-4">
      {messages.length === 0 && !isLoading && (
        <div className="flex items-center justify-center h-full text-center">
          <div>
            <p className="text-lg font-semibold text-slate-900">Start a conversation</p>
            <p className="text-sm text-slate-600 mt-2">Ask about your infrastructure, incidents, or deployments</p>
          </div>
        </div>
      )}

      {messages.map((msg, idx) => (
        <div key={idx}>
          {msg.type === 'tool_call' ? (
            <div className="my-2 flex justify-center">
              <div className="w-full max-w-2xl">
                <ToolCallCard step={msg} />
              </div>
            </div>
          ) : (
            <div
              className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-xs px-4 py-3 rounded-2xl ${
                  msg.role === 'user'
                    ? 'bg-sky-500 text-white rounded-br-none'
                    : 'bg-slate-100 text-slate-900 rounded-bl-none'
                }`}
              >
                {msg.role === 'assistant' && msg.meta && (
                  <p className="mb-2 text-[10px] uppercase tracking-[0.14em] text-slate-500">
                    {msg.meta.source}
                    {prettyService(msg.meta.service) ? ` | ${prettyService(msg.meta.service)}` : ''}
                  </p>
                )}
                <p className="text-sm leading-relaxed">{msg.content}</p>
              </div>
            </div>
          )}
        </div>
      ))}

      {isLoading && (
        <div className="flex justify-start">
          <div className="bg-slate-100 text-slate-900 px-4 py-3 rounded-2xl rounded-bl-none">
            <div className="flex space-x-2">
              <div className="w-2 h-2 bg-slate-500 rounded-full animate-bounce"></div>
              <div className="w-2 h-2 bg-slate-500 rounded-full animate-bounce delay-100"></div>
              <div className="w-2 h-2 bg-slate-500 rounded-full animate-bounce delay-200"></div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
