// Small fetch wrapper: adds the login token, and turns API errors into readable messages.
const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const KEY = 'repairiq_session'

export const loadSession = () => { try { return JSON.parse(localStorage.getItem(KEY)) } catch { return null } }
export const saveSession = s => (s ? localStorage.setItem(KEY, JSON.stringify(s)) : localStorage.removeItem(KEY))

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status }
}

function readable(detail) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map(d => `${(d.loc || []).slice(1).join('.')}: ${d.msg}`).join('; ')
  return 'Something went wrong'
}

export async function api(path, { method = 'GET', body, params } = {}) {
  const url = new URL(BASE + path)
  Object.entries(params || {}).forEach(([k, v]) => { if (v !== '' && v != null) url.searchParams.set(k, v) })
  const session = loadSession()
  let res
  try {
    res = await fetch(url, {
      method,
      headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...(session ? { Authorization: `Bearer ${session.token}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError('Cannot reach the server. Is the API running on ' + BASE + '?', 0)
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    if (res.status === 401 && session) window.dispatchEvent(new Event('repairiq-logout'))
    throw new ApiError(readable(data?.detail), res.status)
  }
  return data
}
