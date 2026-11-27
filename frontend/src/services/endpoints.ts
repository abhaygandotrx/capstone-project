import { api } from './api'
import type {
  AuditLog,
  IntegrationStatus,
  Job,
  Me,
  Notification,
  Overview,
  Page,
  Role,
  TokenResponse,
  User,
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
