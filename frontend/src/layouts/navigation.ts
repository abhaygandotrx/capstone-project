import {
  Activity,
  AppWindow,
  Bot,
  Boxes,
  GitBranch,
  GitFork,
  LayoutDashboard,
  Rocket,
  ScrollText,
  Settings,
  ShieldCheck,
  Siren,
  FileClock,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** Permission required to see the item. */
  permission?: string
  /** Implementation phase in which this module is delivered (shown on not-yet-built pages). */
  phase: number
  /** True once the module is implemented; false items render the honest "not built yet" page. */
  ready?: boolean
  summary: string
}

export const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Operate',
    items: [
      { to: '/', label: 'Overview', icon: LayoutDashboard, phase: 1, ready: true, summary: 'Platform-wide health and activity.' },
      {
        to: '/applications',
        label: 'Applications',
        icon: AppWindow,
        phase: 2,
        ready: true,
        summary: 'Register applications, connect GitHub repositories, configure branches, builds and environments.',
      },
      {
        to: '/repositories',
        label: 'Repositories',
        icon: GitFork,
        phase: 2,
        ready: true,
        summary: 'Connected GitHub repositories, branches, commit history and signed webhook deliveries.',
      },
      {
        to: '/pipelines',
        label: 'Pipelines',
        icon: GitBranch,
        phase: 3,
        summary: 'Jenkins-driven CI/CD: 11-stage pipeline runs, stage durations, build logs and failure reasons.',
      },
      {
        to: '/deployments',
        label: 'Deployments',
        icon: Rocket,
        phase: 8,
        summary: 'Version history, rolling / blue-green / canary strategies, rollback controls and health verification.',
      },
      {
        to: '/kubernetes',
        label: 'Kubernetes',
        icon: Boxes,
        phase: 4,
        summary: 'Cluster, nodes, namespaces, pods, deployments and services via a restricted service account.',
      },
    ],
  },
  {
    title: 'Observe',
    items: [
      {
        to: '/monitoring',
        label: 'Monitoring',
        icon: Activity,
        phase: 5,
        summary: 'Prometheus-backed CPU, memory, network, restarts, latency, request and error rates.',
      },
      {
        to: '/logs',
        label: 'Logs',
        icon: ScrollText,
        phase: 5,
        summary: 'Loki-backed centralized log search with level, time and application filters.',
      },
      {
        to: '/incidents',
        label: 'Incidents',
        icon: Siren,
        phase: 6,
        summary: 'Detected incidents, AI root-cause analysis, recommended and executed recovery actions.',
      },
      {
        to: '/assistant',
        label: 'AI Assistant',
        icon: Bot,
        phase: 6,
        summary: 'Ask about system health, submit logs for analysis, and get evidence-backed recommendations.',
      },
    ],
  },
  {
    title: 'Govern',
    items: [
      {
        to: '/security',
        label: 'Security',
        icon: ShieldCheck,
        phase: 9,
        summary: 'Trivy, Bandit, Checkov and SonarQube findings with severity and remediation guidance.',
      },
      {
        to: '/audit',
        label: 'Audit Log',
        icon: FileClock,
        permission: 'audit:read',
        phase: 1,
        ready: true,
        summary: 'Every security-relevant and state-changing action.',
      },
      { to: '/settings', label: 'Settings', icon: Settings, phase: 1, ready: true, summary: 'Profile, users and integrations.' },
    ],
  },
]

export const ALL_NAV_ITEMS = NAV_SECTIONS.flatMap((s) => s.items)
