import { useState } from 'react'
import type { ToolCallStep } from '../services/chatService'

interface ToolCallCardProps {
  step: ToolCallStep
}

export default function ToolCallCard({ step }: ToolCallCardProps) {
  const [isOutputOpen, setIsOutputOpen] = useState(false)
  const serviceLabel =
    step.service === 'aws'
      ? 'AWS'
      : step.service === 'jenkins'
      ? 'Jenkins'
      : step.service === 'kubernetes'
      ? 'Kubernetes'
      : null

  return (
    <div className="w-full rounded-xl border border-slate-700 bg-slate-900 text-slate-100 shadow-sm">
      <div className="border-b border-slate-700 px-4 py-3">
        <p className="text-xs uppercase tracking-[0.18em] text-slate-400">Tool Execution</p>
        {serviceLabel && (
          <p className="mt-1 text-[10px] uppercase tracking-[0.16em] text-emerald-300">{serviceLabel}</p>
        )}
        <p className="mt-1 font-mono text-sm text-cyan-300">{step.tool}</p>
      </div>

      <div className="space-y-3 px-4 py-3">
        <div>
          <p className="mb-1 text-xs uppercase tracking-[0.15em] text-slate-400">Input</p>
          <pre className="overflow-x-auto rounded-md bg-slate-950 p-3 font-mono text-xs leading-relaxed text-slate-200">
            {JSON.stringify(step.input, null, 2)}
          </pre>
        </div>

        <div>
          <button
            type="button"
            onClick={() => setIsOutputOpen((prev) => !prev)}
            className="text-xs uppercase tracking-[0.15em] text-amber-300 hover:text-amber-200"
          >
            {isOutputOpen ? 'Hide Output' : 'Show Output'}
          </button>

          {isOutputOpen && (
            <pre className="mt-2 max-h-64 overflow-auto rounded-md bg-slate-950 p-3 font-mono text-xs leading-relaxed text-amber-100">
              {step.output}
            </pre>
          )}
        </div>
      </div>
    </div>
  )
}