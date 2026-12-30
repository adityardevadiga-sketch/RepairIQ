import { useState } from 'react'
import { api } from '../api'
import { Field, FaultOptions, Loading, ModelOptions, Msg, inr, pct, useAction, useCatalog, useLoad } from '../ui'

export default function Insights({ role }) {
  const { data: cat, error } = useCatalog()
  if (error) return <Msg error={error} />
  if (!cat) return <Loading />
  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Insights</h2>
          <p className="mu">What repairs cost, how shops perform, and what breaks most often.</p>
        </div>
      </div>
      <Estimator cat={cat} />
      <Ranking />
      <TrustAudit />
      <Failures cat={cat} />
      <CostByFault />
      {role === 'repairer' && <SpareParts />}
    </div>
  )
}

function Estimator({ cat }) {
  const [m, setM] = useState(String(cat.models[0].device_model_id))
  const [f, setF] = useState(String(cat.faults[0].fault_id))
  const { data, error } = useLoad(() => api('/analytics/estimate', { params: { device_model_id: m, fault_id: f } }), [m, f])
  return (
    <div className="card">
      <h3>Cost estimator</h3>
      <div className="grid">
        <Field label="Device model"><select value={m} onChange={e => setM(e.target.value)}><ModelOptions models={cat.models} /></select></Field>
        <Field label="Fault"><select value={f} onChange={e => setF(e.target.value)}><FaultOptions faults={cat.faults} /></select></Field>
      </div>
      <Msg error={error} />
      {data && (data.repairs === 0
        ? <p className="mu">No repairs recorded for this device and fault yet.</p>
        : <div className="estimate-banner">Based on <b>{data.repairs}</b> repairs by {data.repairers} shops: typically <b>{inr(data.typical_low)} to {inr(data.typical_high)}</b> (range {inr(data.min_cost)} to {inr(data.max_cost)}), about {data.avg_days} days, {pct(data.success_rate_pct)} successful.</div>)}
    </div>
  )
}

function Ranking() {
  const [sort, setSort] = useState('repairs_completed')
  const { data, error } = useLoad(() => api('/analytics/repairers', { params: { sort, order: sort === 'avg_total_cost' || sort === 'avg_days' ? 'asc' : 'desc' } }), [sort])
  return (
    <div className="card scroll">
      <div className="row" style={{ marginBottom: '10px' }}><h3>Repairers</h3>
        <label className="inline">Sort by
          <select value={sort} onChange={e => setSort(e.target.value)}>
            <option value="repairs_completed">Most repairs</option><option value="success_rate_pct">Success rate</option>
            <option value="avg_rating">Rating</option><option value="avg_total_cost">Lowest cost</option><option value="avg_days">Fastest</option>
          </select>
        </label>
      </div>
      <Msg error={error} />
      {!data ? <Loading /> : (
        <table>
          <thead><tr><th>Shop</th><th>Area</th><th>Repairs</th><th>Success</th><th>Avg cost</th><th>Avg days</th><th>Rating</th></tr></thead>
          <tbody>{data.map((r, i) => (
            <tr key={r.repairer_id}>
              <td><span className="rank-badge">{i + 1}</span><b>{r.shop_name}</b><div className="mu" style={{ marginLeft: '40px' }}>{r.technician_name}</div></td>
              <td>{r.area}</td><td>{r.repairs_completed}</td>
              <td><span className="chip ok">{pct(r.success_rate_pct)}</span></td><td>{inr(r.avg_total_cost)}</td><td>{r.avg_days ?? '–'}</td><td>{r.avg_rating ?? '–'}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  )
}

function TrustAudit() {
  const { data, error, reload } = useLoad(() => api('/analytics/trust-audit'), [])
  const act = useAction()
  const [syncMsg, setSyncMsg] = useState('')
  const syncNow = () => act.run(async () => {
    const res = await api('/analytics/sync-external', { method: 'POST' })
    setSyncMsg(res.osm_reachable === false
      ? `OpenStreetMap could not be reached. Kept the last verified data for ${res.osm_verified}/${res.synced} shops`
      : `Synced ${res.osm_verified}/${res.synced} shops live from OpenStreetMap${res.google_live ? ` + ${res.google_live} Google Places` : ''}`)
    await reload()
  })
  return (
    <div className="card scroll">
      <div className="row" style={{ marginBottom: '10px' }}>
        <div>
          <h3>Can you trust the numbers?</h3>
          <p className="mu">Success rates adjusted for small samples, devices that came back within 90 days, and how far bills moved from the estimate. Locations come from OpenStreetMap.</p>
        </div>
        <div className="row" style={{ gap: '8px' }}>
          <span className="tag-chip">Live OSM + MongoDB</span>
          <button className="btn small ghost" type="button" disabled={act.busy} onClick={syncNow}>
            {act.busy ? 'Syncing…' : 'Sync locations and ratings'}
          </button>
        </div>
      </div>
      {syncMsg && <p className="estimate-banner">{syncMsg}</p>}
      <Msg error={error || act.error} />
      {!data ? <Loading /> : (
        <table>
          <thead>
            <tr>
              <th>Shop &amp; OpenStreetMap</th>
              <th>Bayesian success</th>
              <th>Bounce-backs</th>
              <th>Quote drift</th>
              <th>Google rating</th>
              <th>Trust score</th>
              <th>Audit status</th>
            </tr>
          </thead>
          <tbody>{data.map(r => {
            const ext = r.external_signal
            const gRat = ext?.google_rating
            const gCnt = ext?.google_review_count
            const statusClass = r.divergence_alert || r.trust_status === 'Flagged'
              ? 'er'
              : (r.trust_status === 'Watch' ? 'warn' : r.trust_status === 'New' ? '' : 'ok')
            const statusLabel = r.divergence_alert ? 'Needs a closer look' : r.trust_status
            return (
              <tr key={r.repairer_id}>
                <td>
                  <b>{r.shop_name}</b>
                  <div className="tag-list" style={{ margin: '4px 0 0' }}>
                    <span className={`chip ${ext?.osm_verified ? 'ok' : 'warn'}`}>
                      {ext?.osm_verified ? 'On OpenStreetMap' : 'Exact location not confirmed'}
                    </span>
                    {ext?.osm_url && <a className="tag-chip" href={ext.osm_url} target="_blank" rel="noreferrer">OSM Map</a>}
                    {ext?.osm_website && <a className="tag-chip" href={ext.osm_website} target="_blank" rel="noreferrer">Site</a>}
                  </div>
                </td>
                <td><span className="chip ok">{pct(r.bayesian_success_pct)}</span></td>
                <td>{r.bounce_back_count > 0 ? <span className="chip er">{r.bounce_back_count}</span> : '0'}</td>
                <td className="mono">{Number(r.avg_quote_drift_pct) >= 0 ? `+${r.avg_quote_drift_pct}%` : `${r.avg_quote_drift_pct}%`}</td>
                <td>
                  {gRat != null
                    ? <><b>{gRat}</b> <span className="stars">★</span> <span className="mu">{gCnt != null ? `(${gCnt})` : ''}</span></>
                    : ext?.google_maps_url
                      ? <a className="tag-chip" href={ext.google_maps_url} target="_blank" rel="noreferrer">View on Google Maps</a>
                      : '–'}
                </td>
                <td><b>{pct(r.blended_trust_score)}</b></td>
                <td><span className={`chip dot ${statusClass}`}>{statusLabel}</span></td>
              </tr>
            )
          })}</tbody>
        </table>
      )}
    </div>
  )
}

function Failures({ cat }) {
  const [m, setM] = useState(String(cat.models[0].device_model_id))
  const { data, error } = useLoad(() => api('/analytics/common-failures', { params: { device_model_id: m, top: 5 } }), [m])
  const max = Math.max(1, ...(data || []).map(r => r.repairs))
  return (
    <div className="card">
      <h3>Most common failures</h3>
      <Field label="Device model"><select value={m} onChange={e => setM(e.target.value)}><ModelOptions models={cat.models} /></select></Field>
      <Msg error={error} />
      {data && data.map(r => (
        <div className="hbar" key={r.fault_name}>
          <span>{r.fault_name}</span>
          <div className="track"><div className="fill" style={{ width: `${(r.repairs / max) * 100}%` }} /></div>
          <b className="num">{r.repairs}</b>
        </div>
      ))}
    </div>
  )
}

function CostByFault() {
  const { data, error } = useLoad(() => api('/analytics/average-cost'), [])
  return (
    <div className="card scroll">
      <h3>Average repair cost by fault type</h3>
      <Msg error={error} />
      {!data ? <Loading /> : (
        <table>
          <thead><tr><th>Device</th><th>Fault type</th><th>Repairs</th><th>Avg labour</th><th>Avg total</th><th>Range</th></tr></thead>
          <tbody>{data.map(r => (
            <tr key={r.device_category + r.fault_category}><td><b>{r.device_category}</b></td><td>{r.fault_category}</td><td>{r.repairs}</td>
              <td>{inr(r.avg_labour)}</td><td><b>{inr(r.avg_total)}</b></td><td className="mu">{inr(r.min_total)} – {inr(r.max_total)}</td></tr>
          ))}</tbody>
        </table>
      )}
    </div>
  )
}

function SpareParts() {
  const { data, error } = useLoad(() => api('/analytics/spare-parts', { params: { limit: 10 } }), [])
  return (
    <div className="card scroll">
      <h3>Spare part usage (all shops)</h3>
      <Msg error={error} />
      {!data ? <Loading /> : (
        <table>
          <thead><tr><th>Part</th><th>Units used</th><th>Repairs</th><th>Parts revenue</th><th>Units in stock</th></tr></thead>
          <tbody>{data.map(p => <tr key={p.part_id}><td><b>{p.part_name}</b></td><td>{p.units_used}</td><td>{p.repairs_using}</td><td>{inr(p.parts_revenue)}</td><td>{p.units_in_stock}</td></tr>)}</tbody>
        </table>
      )}
    </div>
  )
}
