import { api } from '../api'
import { Loading, Msg, Status, useLoad } from '../ui'

export default function RequestList({ role, onOpen }) {
  const { data, error } = useLoad(() => api('/requests'), [])
  if (error) return <Msg error={error} />
  if (!data) return <Loading />
  if (!data.length) return <p className="card mu">{role === 'customer' ? 'No requests yet. Create one from New request.' : 'No requests have selected your shop yet.'}</p>
  return (
    <div>
      <div className="page-head">
        <div>
          <h2>{role === 'customer' ? 'Your repair requests' : 'Assigned repair requests'}</h2>
          <p className="mu">Click any request to inspect diagnostics, hardware specs, parts, and activity timeline.</p>
        </div>
        <span className="chip">{data.length} total</span>
      </div>

      <div className="card scroll">
        <table>
          <thead><tr><th>#</th><th>Device</th><th>Problem</th><th>{role === 'customer' ? 'Repairer' : 'Customer'}</th><th>Date</th><th>Status</th></tr></thead>
          <tbody>
            {data.map(r => (
              <tr key={r.request_id} className="click" onClick={() => onOpen(r.request_id)}>
                <td><span className="id-pill">#{r.request_id}</span></td>
                <td><b>{r.device}</b><div className="mu">{r.reported_fault}</div></td>
                <td className="clip">{r.problem_description}</td>
                <td>{role === 'customer' ? r.selected_shop || '–' : r.customer_name}</td>
                <td className="mono">{r.request_date}</td>
                <td><Status s={r.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
