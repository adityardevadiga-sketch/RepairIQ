import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

export const inr = n => (n == null ? '–' : '₹' + Math.round(Number(n)).toLocaleString('en-IN'))
export const pct = n => (n == null ? '–' : Number(n).toFixed(0) + '%')
const TONE = { Completed: 'ok', Approved: 'ok', Rejected: 'er', Diagnosed: 'wa', 'In Progress': 'wa' }
export const Status = ({ s }) => <span className={'chip dot ' + (TONE[s] || '')}>{s}</span>
export const Field = ({ label, children }) => <label className="f"><span>{label}</span>{children}</label>
export const Msg = ({ error }) => (error ? <p className="err" role="alert">{error}</p> : null)
export const Loading = () => <p className="mu loading-box">Loading…</p>
export const Stars = ({ n }) => <span className="stars" aria-label={`${n} out of 5`}>{'★'.repeat(n)}{'☆'.repeat(5 - n)}</span>

/** Load data when the component appears (and whenever deps change). reload() refreshes it. */
export function useLoad(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: '' })
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(() => fn().then(data => setState({ data, error: '' })).catch(e => setState({ data: null, error: e.message })), deps)
  useEffect(() => { run() }, [run])
  return { ...state, reload: run }
}

/** Wrap a button action: tracks "busy" and shows the error message from the API. */
export function useAction() {
  const [state, set] = useState({ busy: false, error: '' })
  const run = async fn => {
    set({ busy: true, error: '' })
    try { const r = await fn(); set({ busy: false, error: '' }); return r } catch (e) { set({ busy: false, error: e.message }); return undefined }
  }
  return { ...state, run }
}

export const useCatalog = () => useLoad(async () => {
  const [locations, models, faults] = await Promise.all([api('/locations'), api('/device-models'), api('/faults')])
  return { locations, models, faults }
}, [])

export const ModelOptions = ({ models }) => models.map(m => <option key={m.device_model_id} value={m.device_model_id}>{m.category} · {m.brand} {m.model_name}</option>)
export const FaultOptions = ({ faults }) => faults.map(f => <option key={f.fault_id} value={f.fault_id}>{f.fault_category} · {f.fault_name}</option>)
