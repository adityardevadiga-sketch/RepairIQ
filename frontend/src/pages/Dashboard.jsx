import { api } from '../api'
import { Loading, Msg, inr, pct, useLoad } from '../ui'

const Kpi = ({ label, value }) => <div className="kpi"><div className="mu">{label}</div><div className="big">{value}</div></div>

export default function Dashboard() {
  const { data: d, error } = useLoad(() => api('/analytics/my-shop'), [])
  if (error) return <Msg error={error} />
  if (!d) return <Loading />
  const s = d.shop
  const maxRev = Math.max(1, ...d.monthly.map(m => Number(m.revenue)))
  return (
    <div>
      <div className="kpis">
        <Kpi label="Repairs completed" value={s.repairs_completed} />
        <Kpi label="Success rate" value={s.success_rate_pct == null ? '–' : pct(s.success_rate_pct)} />
        <Kpi label="Average rating" value={s.avg_rating == null ? '–' : `${s.avg_rating} / 5`} />
        <Kpi label="Avg repair time" value={s.avg_days == null ? '–' : `${s.avg_days} days`} />
        <Kpi label="Revenue collected" value={inr(d.revenue_collected)} />
        <Kpi label="Payment outstanding" value={inr(d.payment_outstanding)} />
      </div>

      <div className="card">
        <h3>Requests by stage</h3>
        <div className="pipeline">{Object.entries(d.pipeline).map(([k, n]) => <div key={k}><b>{n}</b><span className="mu">{k}</span></div>)}</div>
      </div>

      <div className="card">
        <h3>Monthly revenue</h3>
        {d.monthly.length === 0 ? <p className="mu">No completed repairs yet.</p> : (
          <div className="bars" role="img" aria-label="Monthly revenue chart">
            {d.monthly.map(m => (
              <div className="barcol" key={m.month} title={`${m.month}: ${m.repairs} repairs, ${inr(m.revenue)}`}>
                <div className="bar" style={{ height: `${(Number(m.revenue) / maxRev) * 100}%` }} />
                <span className="mu">{m.month.slice(2)}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="two">
        <div className="card scroll">
          <h3>Top faults</h3>
          <table><thead><tr><th>Fault</th><th>Repairs</th><th>Success</th><th>Avg cost</th></tr></thead>
            <tbody>{d.top_faults.map(f => <tr key={f.fault_name}><td>{f.fault_name}</td><td>{f.repairs}</td><td>{pct(f.success_rate_pct)}</td><td>{inr(f.avg_cost)}</td></tr>)}</tbody></table>
        </div>
        <div className="card scroll">
          <h3>Low stock</h3>
          {d.low_stock.length === 0 ? <p className="mu">Nothing is running low.</p> : (
            <table><thead><tr><th>Part</th><th>Left</th></tr></thead>
              <tbody>{d.low_stock.map(p => <tr key={p.part_id}><td>{p.part_name}</td><td>{p.quantity}</td></tr>)}</tbody></table>
          )}
        </div>
      </div>
    </div>
  )
}
