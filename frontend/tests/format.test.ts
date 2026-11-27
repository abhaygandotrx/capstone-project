import { describe, expect, it } from 'vitest'
import { formatDuration, humanizeAction, initials, timeAgo } from '@/utils/format'

describe('format utils', () => {
  it('formats durations', () => {
    expect(formatDuration(null)).toBe('—')
    expect(formatDuration(42)).toBe('42s')
    expect(formatDuration(95)).toBe('1m 35s')
    expect(formatDuration(120)).toBe('2m')
    expect(formatDuration(3720)).toBe('1h 2m')
  })

  it('formats relative time', () => {
    const now = new Date('2026-11-27T12:00:00Z')
    expect(timeAgo('2026-11-27T11:59:50Z', now)).toBe('just now')
    expect(timeAgo('2026-11-27T11:55:00Z', now)).toBe('5 minutes ago')
    expect(timeAgo('2026-11-26T12:00:00Z', now)).toBe('yesterday')
    expect(timeAgo('2026-08-27T12:00:00Z', now)).toBe('3 months ago')
    expect(timeAgo('2014-02-12T12:00:00Z', now)).toBe('13 years ago')
  })

  it('humanizes audit actions and initials', () => {
    expect(humanizeAction('user.password_changed')).toBe('User password changed')
    expect(initials('Platform Admin', 'x')).toBe('PA')
    expect(initials('', 'ops@example.com')).toBe('OE')
  })
})
