import { useState } from 'react'
import { api } from '../api'
import { Field, FaultOptions, Loading, ModelOptions, Msg, useAction, useCatalog } from '../ui'

export default function NewRequest({ onCreated }) {
  const { data: cat, error } = useCatalog()
  if (error) return <Msg error={error} />
  if (!cat) return <Loading />
  return <Form cat={cat} onCreated={onCreated} />
}

function Form({ cat, onCreated }) {
  const act = useAction()
  const [v, setV] = useState({
    device_model_id: cat.models[0].device_model_id, reported_fault_id: cat.faults[0].fault_id,
    preferred_location_id: cat.locations[0].location_id, device_serial_no: '', problem_description: '',
  })
  const num = k => e => setV({ ...v, [k]: +e.target.value })
  const txt = k => e => setV({ ...v, [k]: e.target.value })

  const submit = async e => {
    e.preventDefault()
    const created = await act.run(() => api('/requests', { method: 'POST', body: { ...v, device_serial_no: v.device_serial_no || null } }))
    if (created) onCreated(created.request_id)
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>New repair request</h2>
          <p className="mu">Describe the device and the problem. Next you will see which repairers have the most relevant experience.</p>
        </div>
      </div>

      <div className="with-aside">
      <form className="card" onSubmit={submit}>
        <div className="grid">
          <Field label="Device model"><select value={v.device_model_id} onChange={num('device_model_id')}><ModelOptions models={cat.models} /></select></Field>
          <Field label="Fault you noticed"><select value={v.reported_fault_id} onChange={num('reported_fault_id')}><FaultOptions faults={cat.faults} /></select></Field>
          <Field label="Preferred location">
            <select value={v.preferred_location_id} onChange={num('preferred_location_id')}>
              {cat.locations.map(l => <option key={l.location_id} value={l.location_id}>{l.area}, {l.city}</option>)}
            </select>
          </Field>
          <Field label="Device serial number (optional)"><input value={v.device_serial_no} onChange={txt('device_serial_no')} maxLength={40} placeholder="e.g. SN-2026-001" /></Field>
        </div>
        <Field label="Problem description"><textarea value={v.problem_description} onChange={txt('problem_description')} minLength={5} required placeholder="e.g. Screen flickers and turns off after a few minutes" /></Field>
        <Msg error={act.error} />
        <button className="btn" disabled={act.busy}>Submit request</button>
      </form>
      <aside>
        <h3>What happens next</h3>
        <ol className="steps">
          <li><b>Compare shops</b>See who has repaired this device and fault before, and what it cost.</li>
          <li><b>Get an estimate</b>The shop you choose inspects the device and sends a price.</li>
          <li><b>You decide</b>No repair starts until you approve the estimate.</li>
          <li><b>Collect it</b>Get your warranty, then confirm the repair worked.</li>
        </ol>
      </aside>
      </div>
    </div>
  )
}
