const API_BASE_URL = 'http://localhost:8000'

export interface JenkinsCredentialsPayload {
  jenkins_url: string
  jenkins_user: string
  jenkins_token: string
}

export interface AwsCredentialsPayload {
  aws_access_key: string
  aws_secret_key: string
  region: string
}

export interface ApiMessageResponse {
  status: 'ok' | 'error' | 'saved'
  message?: string
  jenkins?: {
    url?: string | null
    user?: string | null
  }
  aws?: {
    status?: string
    region?: string | null
  }
  kubernetes?: {
    status?: string
    source?: string | null
  }
}

async function parseResponse<T extends ApiMessageResponse = ApiMessageResponse>(response: Response): Promise<T> {
  const data = (await response.json().catch(() => ({}))) as ApiMessageResponse
  if (!response.ok) {
    throw new Error(data.message || `Request failed: ${response.status} ${response.statusText}`)
  }
  return data as T
}

export async function saveCredentials(payload: JenkinsCredentialsPayload): Promise<ApiMessageResponse> {
  const response = await fetch(`${API_BASE_URL}/credentials`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  })

  return parseResponse(response)
}

export async function saveAwsCredentials(payload: AwsCredentialsPayload): Promise<ApiMessageResponse> {
  const response = await fetch(`${API_BASE_URL}/credentials/aws`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  })

  return parseResponse(response)
}

export async function saveKubernetesCredentials(file: File): Promise<ApiMessageResponse> {
  const formData = new FormData()
  formData.append('kubeconfig', file)

  const response = await fetch(`${API_BASE_URL}/credentials/kubernetes`, {
    method: 'POST',
    body: formData,
  })

  return parseResponse(response)
}

export async function testJenkins(): Promise<ApiMessageResponse> {
  const response = await fetch(`${API_BASE_URL}/test/jenkins`, { method: 'GET' })
  return parseResponse(response)
}

export async function testAws(): Promise<ApiMessageResponse> {
  const response = await fetch(`${API_BASE_URL}/test/aws`, { method: 'GET' })
  return parseResponse(response)
}

export async function testKubernetes(): Promise<ApiMessageResponse> {
  const response = await fetch(`${API_BASE_URL}/test/kubernetes`, { method: 'GET' })
  return parseResponse(response)
}