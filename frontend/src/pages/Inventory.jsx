import { useState } from 'react'
import { api } from '../api'
import { Field, Loading, Msg, inr, useAction, useLoad } from '../ui'

export default function Inventory() {
  const { data, error, reload } = useLoad(async () => {
    const [stock, parts] = await Promise.all([api('/inventory'), api('/parts')])
    return { stock, parts }
  }, [])
  const act = useAction()
  const [part, setPart] = useState('')
  const [qty, setQty] = useState('5')
  if (error) return <Msg error={error} />
  if (!data) return <Loading />
  const partId = part || data.parts[0]?.part_id

  const restock = e => {
    e.preventDefault()
    act.run(async () => { await api('/inventory/restock', { method: 'POST', body: { part_id: +partId, quantity: +qty } }); await reload() })
  }
  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Shop inventory</h2>
          <p className="mu">Track spare part availability and restock low-quantity components.</p>
        </div>
        <span className="chip">{data.stock.length} parts stocked</span>
      </div>

      <form className="card" onSubmit={restock}>
        <h3>Restock</h3>
        <div className="grid">
          <Field label="Part">
            <select value={partId} onChange={e => setPart(e.target.value)}>
              {data.parts.map(p => <option key={p.part_id} value={p.part_id}>{p.part_name}</option>)}
            </select>
          </Field>
          <Field label="Quantity to add"><input type="number" min="1" value={qty} onChange={e => setQty(e.target.value)} /></Field>
        </div>
        <Msg error={act.error} />
        <button className="btn" disabled={act.busy}>Add stock</button>
      </form>
      <div className="card scroll">
        <h3>Your stock ({data.stock.length} parts)</h3>
        <table>
          <thead><tr><th>Part</th><th>Category</th><th>List price</th><th>In stock</th></tr></thead>
          <tbody>{data.stock.map(p => (
            <tr key={p.part_id}><td><b>{p.part_name}</b></td><td><span className="tag-chip">{p.part_category}</span></td><td>{inr(p.list_price)}</td>
              <td>{p.quantity <= 2 ? <span className="chip dot er">{p.quantity} low</span> : <span className="num">{p.quantity}</span>}</td></tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  )
}
