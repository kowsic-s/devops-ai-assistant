const API_BASE_URL = 'http://localhost:8000'

export interface StatusResponse {
  jenkins: 'connected' | 'disconnected'
  kubernetes: 'connected' | 'disconnected'
  aws: 'connected' | 'disconnected'
  details: {
    kubernetes: {
      connected: boolean
      namespace_count: number
      pod_count: number
      pods_with_restarts: number
    }
    aws: {
      connected: boolean
      instance_count: number
      alarm_count: number
    }
    jenkins: {
      connected: boolean
      job_count: number
      failing_count: number
    }
  }
}

export async function getStatus(): Promise<StatusResponse> {
  const response = await fetch(`${API_BASE_URL}/status`, {
    method: 'GET',
  })

  if (!response.ok) {
    throw new Error(`Failed to load status: ${response.status} ${response.statusText}`)
  }

  return response.json()
}