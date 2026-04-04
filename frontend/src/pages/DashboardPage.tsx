import { useCallback, useEffect, useState } from 'react'
import { getStatus, type StatusResponse } from '../services/statusService'

type MetricCardProps = {
  title: string
  value: number
  tone?: 'default' | 'warn' | 'danger'
}

type ConnectionCardProps = {
  title: string
  status: 'connected' | 'disconnected'
}

function MetricCard({ title, value, tone = 'default' }: MetricCardProps) {
  const toneClass =
    tone === 'danger'
      ? 'text-rose-700 bg-rose-50 border-rose-200'
      : tone === 'warn'
        ? 'text-amber-700 bg-amber-50 border-amber-200'
        : 'text-slate-900 bg-white border-slate-200'

  return (
    <article className={`rounded-2xl border p-5 shadow-sm ${toneClass}`}>
      <p className="text-xs uppercase tracking-[0.16em] text-slate-500">{title}</p>
      <p className="mt-3 text-3xl font-semibold">{value}</p>
    </article>
  )
}

function ConnectionCard({ title, status }: ConnectionCardProps) {
  const connected = status === 'connected'

  return (
    <article
      className={`rounded-2xl border p-5 shadow-sm ${
        connected ? 'border-emerald-200 bg-emerald-50' : 'border-rose-200 bg-rose-50'
      }`}
    >
      <p className="text-xs uppercase tracking-[0.16em] text-slate-500">{title}</p>
      <p className={`mt-3 text-xl font-semibold ${connected ? 'text-emerald-700' : 'text-rose-700'}`}>
        {status}
      </p>
    </article>
  )
}

export default function DashboardPage() {
  const [status, setStatus] = useState<StatusResponse | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)

  const loadStatus = useCallback(async () => {
    setIsLoading(true)
    setError(null)

    try {
      const data = await getStatus()
      setStatus(data)
      setLastUpdated(new Date().toLocaleTimeString())
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unable to load status'
      setError(message)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadStatus()
  }, [loadStatus])

  return (
    <section className="space-y-6">
      <header className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">System Dashboard</p>
          <h2 className="mt-2 text-3xl font-semibold text-slate-900">Infrastructure Status</h2>
          <p className="mt-2 text-sm text-slate-600">
            Live snapshot from Kubernetes, AWS, and Jenkins.
          </p>
          {lastUpdated && <p className="mt-2 text-xs text-slate-500">Last updated: {lastUpdated}</p>}
        </div>

        <button
          type="button"
          onClick={() => void loadStatus()}
          disabled={isLoading}
          className="rounded-lg bg-sky-600 px-5 py-2 text-sm font-medium text-white transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-400"
        >
          {isLoading ? 'Refreshing...' : 'Refresh'}
        </button>
      </header>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <ConnectionCard title="Jenkins" status={status?.jenkins ?? 'disconnected'} />
        <ConnectionCard title="Kubernetes" status={status?.kubernetes ?? 'disconnected'} />
        <ConnectionCard title="AWS" status={status?.aws ?? 'disconnected'} />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <MetricCard title="Kubernetes Pods Count" value={status?.details.kubernetes.pod_count ?? 0} />
        <MetricCard
          title="Pods With Restarts"
          value={status?.details.kubernetes.pods_with_restarts ?? 0}
          tone={(status?.details.kubernetes.pods_with_restarts ?? 0) > 0 ? 'warn' : 'default'}
        />
        <MetricCard title="EC2 Instance Count" value={status?.details.aws.instance_count ?? 0} />
        <MetricCard
          title="CloudWatch Alarms"
          value={status?.details.aws.alarm_count ?? 0}
          tone={(status?.details.aws.alarm_count ?? 0) > 0 ? 'warn' : 'default'}
        />
        <MetricCard title="Jenkins Jobs" value={status?.details.jenkins.job_count ?? 0} />
        <MetricCard
          title="Failing Jobs"
          value={status?.details.jenkins.failing_count ?? 0}
          tone={(status?.details.jenkins.failing_count ?? 0) > 0 ? 'danger' : 'default'}
        />
      </div>
    </section>
  )
}
