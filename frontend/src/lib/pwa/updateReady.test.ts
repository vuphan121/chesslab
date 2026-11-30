import { describe, expect, it } from 'vitest'
import { BACKEND_WAIT_MS, updateReady } from './updateReady'

describe('updateReady', () => {
  it('waits when the frontend is unchanged or unknown', () => {
    expect(updateReady('aaa1111', 'aaa1111', 'aaa1111', 0)).toBeNull()
    expect(updateReady('aaa1111', 'unknown', 'aaa1111', 0)).toBeNull()
    expect(updateReady('aaa1111', undefined, 'aaa1111', 0)).toBeNull()
  })

  it('waits while the backend is still on another commit', () => {
    expect(updateReady('aaa1111', 'bbb2222', 'aaa1111', 0)).toBeNull()
  })

  it('offers the update once both report the new commit', () => {
    expect(updateReady('aaa1111', 'bbb2222', 'bbb2222', 0)).toBe('bbb2222')
  })

  it('does not block on a backend with no version endpoint or an unknown build', () => {
    expect(updateReady('aaa1111', 'bbb2222', null, 0)).toBe('bbb2222')
    expect(updateReady('aaa1111', 'bbb2222', 'unknown', 0)).toBe('bbb2222')
  })

  it('stops waiting for a backend that was not redeployed', () => {
    expect(updateReady('aaa1111', 'bbb2222', 'aaa1111', BACKEND_WAIT_MS - 1)).toBeNull()
    expect(updateReady('aaa1111', 'bbb2222', 'aaa1111', BACKEND_WAIT_MS)).toBe('bbb2222')
  })

  it('never offers the running build, however long it has waited', () => {
    expect(updateReady('aaa1111', 'aaa1111', 'bbb2222', BACKEND_WAIT_MS)).toBeNull()
  })
})
