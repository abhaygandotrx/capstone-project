import { api } from './api'
import type {
  Application,
  AuditLog,
  Branch,
  BuildConfig,
  Commit,
  Environment,
  EnvironmentInput,
  IntegrationStatus,
  Job,
  Me,
  Notification,
  Overview,
  Page,
  Repository,
  RepositoryCreated,
  Role,
  TokenResponse,
  User,
  WebhookDelivery,
} from '@/types/api'

export const authApi = {
  login: (email: string, password: string) =>
    api.post<TokenResponse>('/auth/login', { email, password }).then((r) => r.data),
  me: () => api.get<Me>('/auth/me').then((r) => r.data),
  updateProfile: (full_name: string) => api.patch<Me>('/auth/me', { full_name }).then((r) => r.data),
  changePassword: (current_password: string, new_password: string) =>
    api.post('/auth/change-password', { current_password, new_password }).then((r) => r.data),
}

export const usersApi = {
  list: (page = 1, size = 50) => api.get<Page<User>>('/users', { params: { page, size } }).then((r) => r.data),
  create: (body: { email: string; full_name: string; password: string; role: Role }) =>
    api.post<User>('/users', body).then((r) => r.data),
  update: (id: string, body: Partial<{ full_name: string; role: Role; is_active: boolean }>) =>
    api.patch<User>(`/users/${id}`, body).then((r) => r.data),
  remove: (id: string) => api.delete(`/users/${id}`),
}

export const platformApi = {
  overview: () => api.get<Overview>('/dashboard/overview').then((r) => r.data),
  integrations: (refresh = false) =>
    api.get<IntegrationStatus[]>('/integrations', { params: { refresh } }).then((r) => r.data),
  queueIntegrationCheck: () => api.post<Job>('/integrations/check').then((r) => r.data),
  job: (id: string) => api.get<Job>(`/jobs/${id}`).then((r) => r.data),
  auditLogs: (params: { page?: number; size?: number; action?: string; actor?: string }) =>
    api.get<Page<AuditLog>>('/audit-logs', { params }).then((r) => r.data),
  notifications: (unread_only = false) =>
    api.get<Page<Notification>>('/notifications', { params: { unread_only, size: 20 } }).then((r) => r.data),
  unreadCount: () => api.get<{ count: number }>('/notifications/unread-count').then((r) => r.data.count),
  markRead: (id: string) => api.post(`/notifications/${id}/read`),
  markAllRead: () => api.post('/notifications/read-all'),
}

export const repositoriesApi = {
  list: () => api.get<Repository[]>('/repositories').then((r) => r.data),
  get: (id: string) => api.get<Repository>(`/repositories/${id}`).then((r) => r.data),
  connect: (repository: string, access_token?: string) =>
    api.post<RepositoryCreated>('/repositories', { repository, access_token: access_token || null }).then((r) => r.data),
  sync: (id: string) => api.post<Repository>(`/repositories/${id}/sync`).then((r) => r.data),
  setToken: (id: string, access_token: string | null) =>
    api.put<Repository>(`/repositories/${id}/token`, { access_token }).then((r) => r.data),
  remove: (id: string) => api.delete(`/repositories/${id}`),
  branches: (id: string) => api.get<Branch[]>(`/repositories/${id}/branches`).then((r) => r.data),
  commits: (id: string, branch?: string, limit = 20) =>
    api.get<Commit[]>(`/repositories/${id}/commits`, { params: { branch, limit } }).then((r) => r.data),
  deliveries: (id: string, page = 1) =>
    api.get<Page<WebhookDelivery>>(`/repositories/${id}/deliveries`, { params: { page, size: 20 } }).then((r) => r.data),
  registerWebhook: (id: string) => api.post<Repository>(`/repositories/${id}/webhook/register`).then((r) => r.data),
  rotateSecret: (id: string) =>
    api
      .post<{ webhook_secret: string; registered_on_github: boolean }>(`/repositories/${id}/webhook/rotate-secret`)
      .then((r) => r.data),
}

export const applicationsApi = {
  list: (params: { q?: string; page?: number; size?: number } = {}) =>
    api.get<Page<Application>>('/applications', { params }).then((r) => r.data),
  get: (id: string) => api.get<Application>(`/applications/${id}`).then((r) => r.data),
  create: (body: {
    name: string
    display_name?: string
    description?: string
    repository_id?: string | null
    branch?: string
    build_config?: Partial<BuildConfig>
    environments?: EnvironmentInput[]
  }) => api.post<Application>('/applications', body).then((r) => r.data),
  update: (id: string, body: Partial<{ display_name: string; description: string; branch: string; repository_id: string | null; build_config: Partial<BuildConfig> }>) =>
    api.patch<Application>(`/applications/${id}`, body).then((r) => r.data),
  remove: (id: string) => api.delete(`/applications/${id}`),
  addEnvironment: (id: string, body: EnvironmentInput) =>
    api.post<Environment>(`/applications/${id}/environments`, body).then((r) => r.data),
  updateEnvironment: (envId: string, body: Partial<EnvironmentInput>) =>
    api.patch<Environment>(`/environments/${envId}`, body).then((r) => r.data),
  removeEnvironment: (envId: string) => api.delete(`/environments/${envId}`),
}
