import { useState } from 'react'
import { api } from '../api'
import { Field, FaultOptions, Loading, ModelOptions, Msg, Status, Stars, inr, pct, useAction, useCatalog, useLoad } from '../ui'

export default function RequestView({ id, role, onBack }) {
  const { data: req, error, reload } = useLoad(() => api(`/requests/${id}`), [id])
  return (
    <div>
      <button className="link" onClick={onBack}>← All requests</button>
      <Msg error={error} />
      {!req && !error && <Loading />}
      {req && (
        <>
          <Summary req={req} role={role} />
          {role === 'customer' ? <CustomerActions req={req} reload={reload} /> : <RepairerActions req={req} reload={reload} />}
        </>
      )}
    </div>
  )
}

function Summary({ req, role }) {
  const r = req.repair
  return (
    <div className="card">
      <div className="row"><h2>#{req.request_id} · {req.device}</h2><Status s={req.status} /></div>
      <p className="mu">Reported: {req.reported_fault} · {req.preferred_area} · {req.request_date}{req.device_serial_no ? ` · S/N ${req.device_serial_no}` : ''}</p>
      <p style={{ marginTop: '10px', fontSize: '15px' }}>{req.problem_description}</p>
      <p className="mu">{role === 'customer' ? (req.selected_shop ? `Repairer: ${req.selected_shop}` : 'No repairer selected yet') : `Customer: ${req.customer_name}`}</p>

      {req.diagnoses.length > 0 && (
        <div className="section-div">
          <h3>Diagnosis</h3>
          <div className="scroll"><table>
            <thead><tr><th>Date</th><th>Fault found</th><th>Estimate</th><th>Findings</th><th>Decision</th></tr></thead>
            <tbody>{req.diagnoses.map(d => (
              <tr key={d.diagnosis_id}><td className="mono">{d.diagnosis_date}</td><td><b>{d.diagnosed_fault}</b></td><td><b>{inr(d.estimated_cost)}</b></td><td>{d.findings}</td><td><Status s={d.customer_decision} /></td></tr>
            ))}</tbody>
          </table></div>
        </div>
      )}

      {r && (
        <div className="section-div">
          <div className="row" style={{ marginBottom: '6px' }}><h3>Repair</h3><Status s={r.status} /></div>
          <p className="mu">
            Started {r.start_date}{r.completion_date ? ` · completed ${r.completion_date}` : ''} · labour {inr(r.labour_cost)} · total {inr(r.total_cost)} · payment {r.payment_status}
            {r.repair_result ? ` · result: ${r.repair_result}` : ''}
          </p>
          {req.repair_parts.length > 0 && (
            <div className="scroll" style={{ marginTop: '10px' }}><table>
              <thead><tr><th>Part</th><th>Qty</th><th>Unit cost</th></tr></thead>
              <tbody>{req.repair_parts.map(p => <tr key={p.part_id}><td><b>{p.part_name}</b></td><td>{p.quantity}</td><td>{inr(p.unit_cost_at_repair)}</td></tr>)}</tbody>
            </table></div>
          )}
          {r.status === 'Completed' && <p className="estimate-banner" style={{ marginTop: '12px' }}>{r.warranty_period_days ? `Warranty: ${r.warranty_period_days} days, valid until ${r.warranty_end}${r.warranty_terms ? ` (${r.warranty_terms})` : ''}` : 'No warranty'}</p>}
          {req.customer_outcome && (
            <p style={{ marginTop: '6px' }}>
              <span className={`chip dot ${req.customer_outcome.status === 'Confirmed' ? 'ok' : 'warn'}`}>
                Outcome {req.customer_outcome.status.toLowerCase()} by customer
              </span>
              {req.customer_outcome.note ? <span className="mu"> · {req.customer_outcome.note}</span> : null}
            </p>
          )}
          {r.feedback_rating && <p>Customer feedback: <Stars n={r.feedback_rating} />{r.feedback_comments ? ` · ${r.feedback_comments}` : ''}</p>}
        </div>
      )}

      {req.device_specs?.specs && Object.keys(req.device_specs.specs).length > 0 && (
        <div className="section-div">
          <div className="row" style={{ marginBottom: '8px' }}>
            <h3>Device specifications</h3>
            <span className="tag-chip">MongoDB · device_specs</span>
          </div>
          <div className="spec-grid">
            {Object.entries(req.device_specs.specs).map(([k, v]) => (
              <div className="spec-item" key={k}>
                <div className="spec-k">{k.replace(/_/g, ' ')}</div>
                <div className="spec-v">{Array.isArray(v) ? v.join(', ') : String(v)}</div>
              </div>
            ))}
          </div>
          {req.device_specs.repairability_notes && (
            <p className="mu" style={{ marginTop: '6px' }}><b>Repairability:</b> {req.device_specs.repairability_notes}</p>
          )}
        </div>
      )}

      {req.repair_note && (
        <div className="section-div">
          <div className="row" style={{ marginBottom: '8px' }}>
            <h3>Technician repair notes</h3>
            <span className="tag-chip">MongoDB · repair_notes</span>
          </div>
          <div className="note-box">
            {req.repair_note.symptoms?.length > 0 && <p><b>Symptoms:</b> {req.repair_note.symptoms.join('; ')}</p>}
            {req.repair_note.diagnostic_steps?.length > 0 && (
              <div>
                <b>Diagnostic steps:</b>
                <ol style={{ margin: '4px 0 8px 18px' }}>
                  {req.repair_note.diagnostic_steps.map((s, i) => <li key={i}>{s}</li>)}
                </ol>
              </div>
            )}
            {req.repair_note.technician_tips && <p><b>Tips:</b> {req.repair_note.technician_tips}</p>}
            {req.repair_note.tags?.length > 0 && (
              <div className="tag-list">
                {req.repair_note.tags.map(t => <span className="tag-chip" key={t}>#{t}</span>)}
              </div>
            )}
          </div>
        </div>
      )}

      {req.event_log?.length > 0 && (
        <div className="section-div">
          <div className="row" style={{ marginBottom: '8px' }}>
            <h3>Activity timeline</h3>
            <span className="tag-chip">MongoDB · repair_event_log</span>
          </div>
          <div className="scroll"><table>
            <thead><tr><th>Stage</th><th>By</th><th>When</th></tr></thead>
            <tbody>{req.event_log.map((ev, i) => (
              <tr key={i}><td><Status s={ev.stage} /></td><td style={{ textTransform: 'capitalize' }}>{(ev.actor || '').split(':')[0]}</td><td className="mono">{ev.at ? new Date(ev.at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata' }) : ''}</td></tr>
            ))}</tbody>
          </table></div>
        </div>
      )}
    </div>
  )
}

/* ---------------------------------- customer ---------------------------------- */
function CustomerActions({ req, reload }) {
  const act = useAction()
  const pending = req.diagnoses.find(d => d.customer_decision === 'Pending')
  const decide = decision => act.run(async () => {
    await api(`/diagnoses/${pending.diagnosis_id}/decision`, { method: 'POST', body: { decision } })
    await reload()
  })

  if (['Submitted', 'Repairer Selected'].includes(req.status)) return <Compare req={req} reload={reload} />
  if (pending) {
    return (
      <div className="card">
        <h3>Your decision</h3>
        <p>{req.selected_shop} estimates <b>{inr(pending.estimated_cost)}</b> for: {pending.diagnosed_fault}.</p>
        <Msg error={act.error} />
        <button className="btn" disabled={act.busy} onClick={() => decide('Approved')}>Approve estimate</button>
        <button className="btn ghost" disabled={act.busy} onClick={() => decide('Rejected')}>Reject</button>
      </div>
    )
  }
  if (req.status === 'Rejected') return <p className="card mu">You rejected the estimate. {req.selected_shop} can send a new one.</p>
  if (req.status === 'Approved') return <p className="card mu">Estimate approved. {req.selected_shop} will carry out the repair.</p>
  if (req.status === 'Completed' && req.repair) {
    return (
      <>
        {!req.customer_outcome && <OutcomeVerifyCard repairId={req.repair.repair_id} reload={reload} />}
        {!req.repair.feedback_rating && <FeedbackForm repairId={req.repair.repair_id} reload={reload} />}
      </>
    )
  }
  return null
}

function Compare({ req, reload }) {
  const act = useAction()
  const { data, error } = useLoad(() => Promise.all([
    api(`/requests/${req.request_id}/repairers`),
    api('/analytics/estimate', { params: { device_model_id: req.device_model_id, fault_id: req.reported_fault_id } }),
    api('/analytics/repairers'),
  ]), [req.request_id])
  const pick = id => act.run(async () => {
    await api(`/requests/${req.request_id}/select-repairer`, { method: 'POST', body: { repairer_id: id } })
    await reload()
  })
  if (error) return <Msg error={error} />
  if (!data) return <Loading />
  const [ranked, est, everyone] = data

  return (
    <div className="card">
      <h3>Choose a repairer</h3>
      {est.repairs > 0
        ? <div className="estimate-banner">Across <b>{est.repairs}</b> past repairs of this device and fault, the typical cost is <b>{inr(est.typical_low)} to {inr(est.typical_high)}</b>, it takes about {est.avg_days} days, and {pct(est.success_rate_pct)} succeed.</div>
        : <p className="mu">There is no repair history for this device and fault yet.</p>}
      {ranked[0]?.common_tags?.length > 0 && (
        <div className="tag-list">
          <span className="mu">Common diagnostic tags:</span>
          {ranked[0].common_tags.map(t => <span className="tag-chip" key={t}>#{t}</span>)}
        </div>
      )}
      <Msg error={act.error} />
      {ranked.length > 0 ? (
        <div className="scroll"><table>
          <caption className="mu">Match score out of 100: success rate 45, similar repairs 25, cost 15, speed 10, nearby 5. Shops with few repairs are pulled towards an 80% success rate.</caption>
          <thead><tr><th>Repairer</th><th>Match score</th><th>Similar repairs</th><th>Success rate</th><th>Avg cost</th><th>Avg time</th><th></th></tr></thead>
          <tbody>{ranked.map((r, i) => (
            <tr key={r.repairer_id}>
              <td>
                <span className="rank-badge">{i + 1}</span><b>{r.shop_name}</b>
                <div className="mu" style={{ marginLeft: '40px' }}>{r.technician_name} · {r.area}{r.near_preferred ? ' · near you' : ''}</div>
                <div className="trust-meta">
                  <span className={`chip ${r.osm_verified ? 'ok' : 'warn'}`}>{r.osm_verified ? 'On OpenStreetMap' : 'Exact location not confirmed'}</span>
                  {r.osm_url && <a href={r.osm_url} target="_blank" rel="noreferrer">Map</a>}
                  {r.google_maps_url && <a href={r.google_maps_url} target="_blank" rel="noreferrer">Google Maps</a>}
                  {r.google_rating != null && <span><span className="stars">★</span> {r.google_rating} on Google{r.google_review_count != null ? ` (${r.google_review_count})` : ''}</span>}
                  {r.divergence_alert && <span className="chip er">Needs a closer look</span>}
                </div>
              </td>
              <td><div className="score"><b>{Math.round(r.score)}</b><i style={{ '--v': `${r.score}%` }} /></div></td>
              <td>{r.similar_repairs}</td><td><span className="chip ok">{pct(r.success_rate * 100)}</span></td><td>{inr(r.avg_cost)}</td><td>{Number(r.avg_days)} {Number(r.avg_days) === 1 ? 'day' : 'days'}</td>
              <td>{req.selected_repairer_id === r.repairer_id
                ? <span className="chip dot ok">Chosen</span>
                : <button className="btn small" disabled={act.busy} onClick={() => pick(r.repairer_id)}>Select</button>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      ) : (
        <>
          <p>No repairer has handled this exact device and fault yet. You can still pick any shop:</p>
          <div className="scroll"><table>
            <thead><tr><th>Repairer</th><th>Repairs completed</th><th>Success rate</th><th></th></tr></thead>
            <tbody>{everyone.map(r => (
              <tr key={r.repairer_id}><td><b>{r.shop_name}</b><div className="mu">{r.area}</div></td><td>{r.repairs_completed}</td><td>{pct(r.success_rate_pct)}</td>
                <td><button className="btn small" disabled={act.busy} onClick={() => pick(r.repairer_id)}>Select</button></td></tr>
            ))}</tbody>
          </table></div>
        </>
      )}
    </div>
  )
}

function OutcomeVerifyCard({ repairId, reload }) {
  const act = useAction()
  const [note, setNote] = useState('')
  const submit = status => act.run(async () => {
    await api(`/repairs/${repairId}/verify-outcome`, { method: 'POST', body: { status, note } })
    await reload()
  })
  return (
    <div className="card">
      <div className="row" style={{ marginBottom: '6px' }}>
        <h3>Did the repair work?</h3>
        <span className="tag-chip">Customer sign-off · MongoDB</span>
      </div>
      <p className="mu">Confirm whether the device works reliably after pickup, or dispute to log an audit warning.</p>
      <Field label="Verification note (optional)">
        <input value={note} onChange={e => setNote(e.target.value)} maxLength={500} placeholder="e.g. Display bright and touch responsive after 48h test" />
      </Field>
      <Msg error={act.error} />
      <div className="verify-bar">
        <button className="btn" type="button" disabled={act.busy} onClick={() => submit('Confirmed')}>Confirm works properly</button>
        <button className="btn ghost" type="button" disabled={act.busy} onClick={() => submit('Disputed')}>Report issue / Dispute</button>
      </div>
    </div>
  )
}

function FeedbackForm({ repairId, reload }) {
  const act = useAction()
  const [rating, setRating] = useState('5')
  const [comments, setComments] = useState('')
  const send = e => {
    e.preventDefault()
    act.run(async () => { await api(`/repairs/${repairId}/feedback`, { method: 'POST', body: { rating: +rating, comments } }); await reload() })
  }
  return (
    <form className="card" onSubmit={send}>
      <h3>How was the repair?</h3>
      <div className="grid">
        <Field label="Rating"><select value={rating} onChange={e => setRating(e.target.value)}>{[5, 4, 3, 2, 1].map(n => <option key={n} value={n}>{n} / 5</option>)}</select></Field>
        <Field label="Comments"><input value={comments} onChange={e => setComments(e.target.value)} maxLength={1000} /></Field>
      </div>
      <Msg error={act.error} />
      <button className="btn" disabled={act.busy}>Submit feedback</button>
    </form>
  )
}

/* ---------------------------------- repairer ---------------------------------- */
function RepairerActions({ req, reload }) {
  const approved = req.diagnoses.find(d => d.customer_decision === 'Approved')
  if (['Repairer Selected', 'Rejected'].includes(req.status)) return <DiagnosisForm req={req} reload={reload} />
  if (req.status === 'Diagnosed') return <p className="card mu">Waiting for the customer to approve or reject the estimate.</p>
  if (req.status === 'Approved' && !req.repair) return <StartRepair diagnosisId={approved.diagnosis_id} reload={reload} />
  if (req.repair?.status === 'In Progress') return <><Parts req={req} reload={reload} /><RepairNoteForm req={req} reload={reload} /><CompleteForm req={req} reload={reload} /></>
  if (req.repair?.status === 'Completed') return <>{req.repair.payment_status === 'Pending' && <MarkPaid repair={req.repair} reload={reload} />}<RepairNoteForm req={req} reload={reload} /></>
  return null
}

function MarkPaid({ repair, reload }) {
  const act = useAction()
  const pay = () => act.run(async () => { await api(`/repairs/${repair.repair_id}/mark-paid`, { method: 'POST' }); await reload() })
  return (
    <div className="card row">
      <div><h3>Payment of {inr(repair.total_cost)} is pending</h3><p className="mu">Record it once the customer has paid. This cannot be undone.</p><Msg error={act.error} /></div>
      <button className="btn" disabled={act.busy} onClick={pay}>Mark as paid</button>
    </div>
  )
}

function RepairNoteForm({ req, reload }) {
  const r = req.repair
  const existing = req.repair_note
  const act = useAction()
  const [symptoms, setSymptoms] = useState((existing?.symptoms || []).join(', '))
  const [steps, setSteps] = useState((existing?.diagnostic_steps || []).join('\n'))
  const [tips, setTips] = useState(existing?.technician_tips || '')
  const [tags, setTags] = useState((existing?.tags || []).join(', '))

  const save = e => {
    e.preventDefault()
    act.run(async () => {
      await api(`/repairs/${r.repair_id}/notes`, {
        method: 'POST',
        body: {
          symptoms: symptoms.split(',').map(s => s.trim()).filter(Boolean),
          diagnostic_steps: steps.split('\n').map(s => s.trim()).filter(Boolean),
          technician_tips: tips,
          tags: tags.split(',').map(s => s.trim()).filter(Boolean),
        },
      })
      await reload()
    })
  }
  return (
    <form className="card" onSubmit={save}>
      <h3>{existing ? 'Update technician notes (MongoDB)' : 'Add technician notes (MongoDB)'}</h3>
      <div className="grid">
        <Field label="Symptoms (comma-separated)"><input value={symptoms} onChange={e => setSymptoms(e.target.value)} placeholder="e.g. cracked glass, touch dead" /></Field>
        <Field label="Tags (comma-separated)"><input value={tags} onChange={e => setTags(e.target.value)} placeholder="e.g. display_replacement, frame_reseal" /></Field>
      </div>
      <Field label="Diagnostic steps (one per line)"><textarea value={steps} onChange={e => setSteps(e.target.value)} placeholder="Inspected flex cable&#10;Tested replacement panel" /></Field>
      <Field label="Technician tips"><input value={tips} onChange={e => setTips(e.target.value)} maxLength={1000} placeholder="e.g. Reapply waterproof adhesive cleanly" /></Field>
      <Msg error={act.error} />
      <button className="btn small" disabled={act.busy}>Save technician notes</button>
    </form>
  )
}

function DiagnosisForm({ req, reload }) {
  const act = useAction()
  const { data: cat } = useCatalog()
  const [v, setV] = useState({ diagnosed_fault_id: req.reported_fault_id, estimated_cost: '', findings: '' })
  const send = e => {
    e.preventDefault()
    act.run(async () => {
      await api(`/requests/${req.request_id}/diagnosis`, { method: 'POST', body: { ...v, diagnosed_fault_id: +v.diagnosed_fault_id, estimated_cost: +v.estimated_cost } })
      await reload()
    })
  }
  return (
    <form className="card" onSubmit={send}>
      <h3>{req.status === 'Rejected' ? 'Send a new estimate' : 'Record your diagnosis'}</h3>
      <div className="grid">
        <Field label="Fault found">
          <select value={v.diagnosed_fault_id} onChange={e => setV({ ...v, diagnosed_fault_id: e.target.value })}>{cat && <FaultOptions faults={cat.faults} />}</select>
        </Field>
        <Field label="Estimated cost (₹)"><input type="number" min="0" step="any" value={v.estimated_cost} onChange={e => setV({ ...v, estimated_cost: e.target.value })} required /></Field>
      </div>
      <Field label="Findings"><textarea value={v.findings} onChange={e => setV({ ...v, findings: e.target.value })} minLength={3} required /></Field>
      <Msg error={act.error} />
      <button className="btn" disabled={act.busy}>Send diagnosis</button>
    </form>
  )
}

function StartRepair({ diagnosisId, reload }) {
  const act = useAction()
  const [labour, setLabour] = useState('0')
  const start = e => {
    e.preventDefault()
    act.run(async () => { await api(`/diagnoses/${diagnosisId}/start-repair`, { method: 'POST', body: { labour_cost: +labour } }); await reload() })
  }
  return (
    <form className="card" onSubmit={start}>
      <h3>The customer approved the estimate</h3>
      <Field label="Labour cost (₹)"><input type="number" min="0" step="any" value={labour} onChange={e => setLabour(e.target.value)} /></Field>
      <Msg error={act.error} />
      <button className="btn" disabled={act.busy}>Start repair</button>
    </form>
  )
}

function Parts({ req, reload }) {
  const r = req.repair
  const act = useAction()
  const [sel, setSel] = useState('')
  const [qty, setQty] = useState('1')
  const [unit, setUnit] = useState('')
  const { data: usable, error } = useLoad(async () => {
    const [inv, parts] = await Promise.all([api('/inventory'), api('/parts', { params: { device_model_id: req.device_model_id } })])
    const fits = new Set(parts.map(p => p.part_id))
    return inv.filter(i => fits.has(i.part_id))
  }, [req.request_id, req.repair_parts.length])
  const partId = sel || usable?.[0]?.part_id

  const add = e => {
    e.preventDefault()
    act.run(async () => {
      await api(`/repairs/${r.repair_id}/parts`, { method: 'POST', body: { part_id: +partId, quantity: +qty, ...(unit !== '' ? { unit_cost: +unit } : {}) } })
      await reload()
    })
  }
  const remove = id => act.run(async () => { await api(`/repairs/${r.repair_id}/parts/${id}`, { method: 'DELETE' }); await reload() })

  return (
    <div className="card">
      <h3>Parts used</h3>
      {req.repair_parts.length > 0 && (
        <div className="scroll"><table>
          <thead><tr><th>Part</th><th>Qty</th><th>Unit cost</th><th></th></tr></thead>
          <tbody>{req.repair_parts.map(p => (
            <tr key={p.part_id}><td><b>{p.part_name}</b></td><td>{p.quantity}</td><td>{inr(p.unit_cost_at_repair)}</td>
              <td><button className="btn small ghost" disabled={act.busy} onClick={() => remove(p.part_id)}>Remove</button></td></tr>
          ))}</tbody>
        </table></div>
      )}
      <form onSubmit={add}>
        <div className="grid">
          <Field label="Part">
            <select value={partId ?? ''} onChange={e => setSel(e.target.value)}>
              {(usable || []).map(p => <option key={p.part_id} value={p.part_id}>{p.part_name} (stock {p.quantity})</option>)}
            </select>
          </Field>
          <Field label="Quantity"><input type="number" min="1" value={qty} onChange={e => setQty(e.target.value)} /></Field>
          <Field label="Unit cost (₹, blank = list price)"><input type="number" min="0" step="any" value={unit} onChange={e => setUnit(e.target.value)} /></Field>
        </div>
        <Msg error={act.error || error} />
        <button className="btn small" disabled={act.busy || !partId}>Add part</button>
      </form>
    </div>
  )
}

function CompleteForm({ req, reload }) {
  const r = req.repair
  const act = useAction()
  const [v, setV] = useState({ repair_result: 'Successful', payment_status: 'Paid', labour_cost: String(r.labour_cost), warranty_days: '90', warranty_terms: '' })
  const set = k => e => setV({ ...v, [k]: e.target.value })
  const send = e => {
    e.preventDefault()
    act.run(async () => {
      await api(`/repairs/${r.repair_id}/complete`, { method: 'POST', body: { ...v, labour_cost: +v.labour_cost, warranty_days: +v.warranty_days } })
      await reload()
    })
  }
  return (
    <form className="card" onSubmit={send}>
      <h3>Complete the repair</h3>
      <p className="mu">Total so far: {inr(r.total_cost)} (labour + parts).</p>
      <div className="grid">
        <Field label="Result"><select value={v.repair_result} onChange={set('repair_result')}>{['Successful', 'Partially Successful', 'Failed'].map(s => <option key={s}>{s}</option>)}</select></Field>
        <Field label="Payment"><select value={v.payment_status} onChange={set('payment_status')}>{['Paid', 'Pending'].map(s => <option key={s}>{s}</option>)}</select></Field>
        <Field label="Labour cost (₹)"><input type="number" min="0" step="any" value={v.labour_cost} onChange={set('labour_cost')} /></Field>
        <Field label="Warranty (days, 0 = none)"><input type="number" min="0" value={v.warranty_days} onChange={set('warranty_days')} /></Field>
      </div>
      <Field label="Warranty terms"><input value={v.warranty_terms} onChange={e => setV({ ...v, warranty_terms: e.target.value })} maxLength={500} placeholder="e.g. Covers the replaced part only" /></Field>
      <Msg error={act.error} />
      <button className="btn" disabled={act.busy}>Complete repair</button>
    </form>
  )
}
