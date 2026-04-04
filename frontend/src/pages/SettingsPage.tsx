import { useState } from 'react'
import {
  saveAwsCredentials,
  saveCredentials,
  saveKubernetesCredentials,
  testAws,
  testJenkins,
  testKubernetes,
  type AwsCredentialsPayload,
  type JenkinsCredentialsPayload,
} from '../services/settingsService'

type AlertState = {
  type: 'success' | 'error'
  text: string
}

export default function SettingsPage() {
  const [jenkinsForm, setJenkinsForm] = useState<JenkinsCredentialsPayload>({
    jenkins_url: '',
    jenkins_user: '',
    jenkins_token: '',
  })
  const [awsForm, setAwsForm] = useState<AwsCredentialsPayload>({
    aws_access_key: '',
    aws_secret_key: '',
    region: '',
  })
  const [kubeconfigFile, setKubeconfigFile] = useState<File | null>(null)
  const [alert, setAlert] = useState<AlertState | null>(null)
  const [isSavingJenkins, setIsSavingJenkins] = useState(false)
  const [isSavingAws, setIsSavingAws] = useState(false)
  const [isSavingKubernetes, setIsSavingKubernetes] = useState(false)
  const [activeTest, setActiveTest] = useState<'jenkins' | 'aws' | 'kubernetes' | null>(null)

  const onJenkinsChange = (key: keyof JenkinsCredentialsPayload, value: string) => {
    setJenkinsForm((prev) => ({ ...prev, [key]: value }))
  }

  const onAwsChange = (key: keyof AwsCredentialsPayload, value: string) => {
    setAwsForm((prev) => ({ ...prev, [key]: value }))
  }

  const onSaveJenkins = async () => {
    setAlert(null)
    setIsSavingJenkins(true)
    try {
      const result = await saveCredentials(jenkinsForm)
      setAlert({
        type: 'success',
        text: result.message || 'Jenkins credentials saved successfully.',
      })
    } catch (err) {
      setAlert({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to save Jenkins credentials.',
      })
    } finally {
      setIsSavingJenkins(false)
    }
  }

  const onSaveAws = async () => {
    setAlert(null)
    setIsSavingAws(true)
    try {
      const result = await saveAwsCredentials(awsForm)
      setAlert({
        type: 'success',
        text: result.message || 'AWS credentials saved successfully.',
      })
    } catch (err) {
      setAlert({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to save AWS credentials.',
      })
    } finally {
      setIsSavingAws(false)
    }
  }

  const onSaveKubernetes = async () => {
    setAlert(null)
    if (!kubeconfigFile) {
      setAlert({ type: 'error', text: 'Select a kubeconfig file before saving.' })
      return
    }

    setIsSavingKubernetes(true)
    try {
      const result = await saveKubernetesCredentials(kubeconfigFile)
      setAlert({
        type: 'success',
        text: result.message || 'Kubernetes kubeconfig saved successfully.',
      })
    } catch (err) {
      setAlert({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to save Kubernetes credentials.',
      })
    } finally {
      setIsSavingKubernetes(false)
    }
  }

  const runTest = async (target: 'jenkins' | 'aws' | 'kubernetes') => {
    setAlert(null)
    setActiveTest(target)
    try {
      const result =
        target === 'jenkins'
          ? await testJenkins()
          : target === 'aws'
            ? await testAws()
            : await testKubernetes()

      if (result.status === 'error') {
        setAlert({ type: 'error', text: result.message || `${target} test failed.` })
      } else {
        setAlert({ type: 'success', text: result.message || `${target} test succeeded.` })
      }
    } catch (err) {
      setAlert({
        type: 'error',
        text: err instanceof Error ? err.message : `Failed to test ${target}.`,
      })
    } finally {
      setActiveTest(null)
    }
  }

  return (
    <section className="space-y-6">
      <header className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">Configuration</p>
        <h2 className="mt-2 text-3xl font-semibold text-slate-900">Settings</h2>
        <p className="mt-2 text-sm text-slate-600">Manage Jenkins, AWS, and Kubernetes credentials from the UI without restarting the backend.</p>
      </header>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4 xl:col-span-1">
          <h3 className="text-lg font-semibold text-slate-900">Jenkins Credentials</h3>

          <div className="grid gap-4 md:grid-cols-2">
            <label className="space-y-2 md:col-span-2">
              <span className="text-sm font-medium text-slate-700">URL</span>
              <input
                type="url"
                value={jenkinsForm.jenkins_url}
                onChange={(e) => onJenkinsChange('jenkins_url', e.target.value)}
                placeholder="https://jenkins.example.com"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              />
            </label>

            <label className="space-y-2">
              <span className="text-sm font-medium text-slate-700">Username</span>
              <input
                type="text"
                value={jenkinsForm.jenkins_user}
                onChange={(e) => onJenkinsChange('jenkins_user', e.target.value)}
                placeholder="jenkins-user"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              />
            </label>

            <label className="space-y-2">
              <span className="text-sm font-medium text-slate-700">Token</span>
              <input
                type="password"
                value={jenkinsForm.jenkins_token}
                onChange={(e) => onJenkinsChange('jenkins_token', e.target.value)}
                placeholder="********"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              />
            </label>
          </div>

          <div className="pt-2">
            <button
              type="button"
              onClick={() => void onSaveJenkins()}
              disabled={isSavingJenkins}
              className="rounded-lg bg-sky-600 px-5 py-2 text-sm font-medium text-white transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-400"
            >
              {isSavingJenkins ? 'Saving...' : 'Save Jenkins'}
            </button>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4 xl:col-span-1">
          <h3 className="text-lg font-semibold text-slate-900">AWS Credentials</h3>

          <div className="grid gap-4">
            <label className="space-y-2">
              <span className="text-sm font-medium text-slate-700">Access Key</span>
              <input
                type="text"
                value={awsForm.aws_access_key}
                onChange={(e) => onAwsChange('aws_access_key', e.target.value)}
                placeholder="AKIA..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              />
            </label>

            <label className="space-y-2">
              <span className="text-sm font-medium text-slate-700">Secret Key</span>
              <input
                type="password"
                value={awsForm.aws_secret_key}
                onChange={(e) => onAwsChange('aws_secret_key', e.target.value)}
                placeholder="********"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              />
            </label>

            <label className="space-y-2">
              <span className="text-sm font-medium text-slate-700">Region</span>
              <input
                type="text"
                value={awsForm.region}
                onChange={(e) => onAwsChange('region', e.target.value)}
                placeholder="us-east-1"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-sky-500"
              />
            </label>
          </div>

          <div className="pt-2">
            <button
              type="button"
              onClick={() => void onSaveAws()}
              disabled={isSavingAws}
              className="rounded-lg bg-sky-600 px-5 py-2 text-sm font-medium text-white transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-400"
            >
              {isSavingAws ? 'Saving...' : 'Save AWS'}
            </button>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4 xl:col-span-1">
          <h3 className="text-lg font-semibold text-slate-900">Kubernetes Config</h3>

          <div className="space-y-3">
            <label className="block space-y-2">
              <span className="text-sm font-medium text-slate-700">Kubeconfig File</span>
              <input
                type="file"
                accept=".yaml,.yml"
                onChange={(e) => setKubeconfigFile(e.target.files?.[0] ?? null)}
                className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-slate-100 file:px-4 file:py-2 file:text-sm file:font-medium file:text-slate-700 hover:file:bg-slate-200"
              />
            </label>

            <p className="text-xs text-slate-500">
              {kubeconfigFile ? `Selected: ${kubeconfigFile.name}` : 'Upload a kubeconfig file to reconfigure the Kubernetes client immediately.'}
            </p>
          </div>

          <div className="pt-2">
            <button
              type="button"
              onClick={() => void onSaveKubernetes()}
              disabled={isSavingKubernetes}
              className="rounded-lg bg-sky-600 px-5 py-2 text-sm font-medium text-white transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-400"
            >
              {isSavingKubernetes ? 'Saving...' : 'Save Kubernetes'}
            </button>
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h3 className="text-lg font-semibold text-slate-900">Connection Tests</h3>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => void runTest('jenkins')}
            disabled={activeTest !== null}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:text-slate-400"
          >
            {activeTest === 'jenkins' ? 'Testing Jenkins...' : 'Test Jenkins'}
          </button>
          <button
            type="button"
            onClick={() => void runTest('aws')}
            disabled={activeTest !== null}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:text-slate-400"
          >
            {activeTest === 'aws' ? 'Testing AWS...' : 'Test AWS'}
          </button>
          <button
            type="button"
            onClick={() => void runTest('kubernetes')}
            disabled={activeTest !== null}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:text-slate-400"
          >
            {activeTest === 'kubernetes' ? 'Testing Kubernetes...' : 'Test Kubernetes'}
          </button>
        </div>
      </div>

      {alert && (
        <div
          className={`rounded-xl border p-4 text-sm ${
            alert.type === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          {alert.text}
        </div>
      )}
    </section>
  )
}