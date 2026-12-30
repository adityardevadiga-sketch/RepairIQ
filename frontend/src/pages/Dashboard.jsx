import { api } from '../api'
import { Loading, Msg, inr, pct, useLoad } from '../ui'

const Kpi = ({ label, value, tone = '' }) => (
  <div className={`kpi ${tone}`}>
    <div className="mu">{label}</div>
    <div className="big">{value}</div>
  </div>
)

export default function Dashboard() {
  const { data: d, error } = useLoad(() => api('/analytics/my-shop'), [])
  if (error) return <Msg error={error} />
  if (!d) return <Loading />
  const s = d.shop
  const maxRev = Math.max(1, ...d.monthly.map(m => Number(m.revenue)))
  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Shop dashboard</h2>
          <p className="mu">How {s.shop_name} is doing, and what needs attention.</p>
        </div>
        <span className="chip">{s.area}, {s.city}</span>
      </div>

      <div className="kpis">
        <Kpi label="Repairs completed" value={s.repairs_completed} />
        <Kpi label="Success rate" value={s.success_rate_pct == null ? '–' : pct(s.success_rate_pct)} tone="ok" />
        <Kpi label="Average rating" value={s.avg_rating == null ? '–' : `${s.avg_rating} / 5`} tone="wa" />
        <Kpi label="Avg repair time" value={s.avg_days == null ? '–' : `${s.avg_days} days`} />
        <Kpi label="Revenue collected" value={inr(d.revenue_collected)} tone="ok" />
        <Kpi label="Payment outstanding" value={inr(d.payment_outstanding)} tone="wa" />
      </div>

      <div className="card">
        <h3>Requests by stage</h3>
        <div className="pipeline">
          {Object.entries(d.pipeline).map(([k, n]) => (
            <div className="pipe-step" key={k}>
              <b>{n}</b>
              <span className="mu">{k}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="row">
          <h3>Monthly revenue</h3>
          <span className="mu">Completed repair revenue by month</span>
        </div>
        {d.monthly.length === 0 ? <p className="mu">No completed repairs yet.</p> : (
          <div className="bars" role="img" aria-label="Monthly revenue chart">
            {d.monthly.map(m => (
              <div className="barcol" key={m.month} title={`${m.month}: ${m.repairs} repairs, ${inr(m.revenue)}`}>
                <span className="mu mono" style={{ fontSize: '13px' }}>{inr(m.revenue)}</span>
                <div className="bar" style={{ height: `calc((100% - 56px) * ${Number(m.revenue) / maxRev})` }} />
                <span className="mu mono">{new Date(m.month + '-01').toLocaleDateString('en-IN', { month: 'short', year: '2-digit' })}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="two">
        <div className="card scroll">
          <h3>Top faults</h3>
          <table><thead><tr><th>Fault</th><th>Repairs</th><th>Success</th><th>Avg cost</th></tr></thead>
            <tbody>{d.top_faults.map(f => <tr key={f.fault_name}><td><b>{f.fault_name}</b></td><td>{f.repairs}</td><td><span className="chip ok">{pct(f.success_rate_pct)}</span></td><td>{inr(f.avg_cost)}</td></tr>)}</tbody></table>
        </div>
        <div className="card scroll">
          <h3>Low stock</h3>
          {d.low_stock.length === 0 ? <p className="mu">Nothing is running low.</p> : (
            <table><thead><tr><th>Part</th><th>Left</th></tr></thead>
              <tbody>{d.low_stock.map(p => <tr key={p.part_id}><td>{p.part_name}</td><td><span className="chip er dot">{p.quantity} left</span></td></tr>)}</tbody></table>
          )}
        </div>
      </div>
    </div>
  )
}
