// Types mirror the backend Pydantic schemas (backend/app/schemas).

export type Role = 'admin' | 'developer' | 'viewer'
export type Severity = 'critical' | 'high' | 'medium' | 'low'
export type IncidentStatus = 'detected' | 'investigating' | 'resolved' | 'closed'
export type DeploymentStatus = 'pending' | 'in_progress' | 'paused' | 'succeeded' | 'failed' | 'rolled_back'
export type DeploymentStrategy = 'rolling' | 'blue-green' | 'canary'
export type JobStatus = 'pending' | 'running' | 'succeeded' | 'failed'
export type IntegrationState = 'connected' | 'unavailable' | 'not_configured' | 'degraded'

export interface Page<T> {
  items: T[]
  total: number
  page: number
  size: number
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface User {
  id: string
  email: string
  full_name: string
  role: Role
  is_active: boolean
  last_login_at: string | null
  created_at: string
}

export interface Me extends User {
  permissions: string[]
}

export interface MetricValue {
  available: boolean
  value: number | null
  unit: string
  reason: string | null
  source: string | null
}

export interface RecentDeployment {
  id: string
  application: string
  environment: string
  version: string
  strategy: DeploymentStrategy
  status: DeploymentStatus
  created_at: string
  duration_seconds: number | null
}

export interface RecentIncident {
  id: string
  title: string
  severity: Severity
  status: IncidentStatus
  affected_service: string
  detected_at: string
}

export interface ActivityItem {
  id: string
  created_at: string
  actor_email: string
  action: string
  resource_type: string
  resource_id: string | null
}

export interface DailyDeployments {
  date: string
  succeeded: number
  failed: number
  rolled_back: number
}

export interface DailyIncidents {
  date: string
  critical: number
  high: number
  medium: number
  low: number
}

export interface Overview {
  generated_at: string
  applications_total: number
  active_deployments: number
  healthy_services: number
  unhealthy_services: number
  unknown_services: number
  open_incidents: number
  pipeline_success_rate: number | null
  pipelines_finished_30d: number
  avg_deployment_duration_seconds: number | null
  running_containers: MetricValue
  cluster_health: MetricValue
  cpu_utilization: MetricValue
  memory_utilization: MetricValue
  error_rate: MetricValue
  recent_deployments: RecentDeployment[]
  recent_incidents: RecentIncident[]
  recent_activity: ActivityItem[]
  deployment_history: DailyDeployments[]
  incident_trend: DailyIncidents[]
}

export interface IntegrationStatus {
  name: string
  state: IntegrationState
  detail: string
  url: string | null
  latency_ms: number | null
  checked_at: string
}

export interface AuditLog {
  id: string
  created_at: string
  actor_email: string
  action: string
  resource_type: string
  resource_id: string | null
  outcome: string
  details: Record<string, unknown>
  ip_address: string | null
  request_id: string | null
}

export interface Notification {
  id: string
  created_at: string
  type: string
  severity: Severity
  title: string
  message: string
  link: string | null
  read_at: string | null
}

export interface Job {
  id: string
  type: string
  status: JobStatus
  progress: number
  resource_type: string | null
  resource_id: string | null
  result: Record<string, unknown>
  error: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}
