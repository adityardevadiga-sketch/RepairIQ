import { useEffect, useMemo, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { api } from '../api'
import { Loading, Msg, inr, pct, useLoad } from '../ui'

// Middle of each service area. Used only for shops that have no exact OpenStreetMap location yet.
const AREA = {
  Koramangala: [12.935, 77.624], Indiranagar: [12.972, 77.641], Jayanagar: [12.93, 77.583], 'HSR Layout': [12.912, 77.645],
  Whitefield: [12.97, 77.75], 'BTM Layout': [12.916, 77.61], Malleshwaram: [13.003, 77.57], 'Electronic City': [12.845, 77.66],
  Marathahalli: [12.957, 77.701], Rajajinagar: [12.991, 77.554],
}
const SORTS = {
  google: ['Google rating', (a, b) => (b.ext.google_rating ?? -1) - (a.ext.google_rating ?? -1)],
  success: ['Success rate', (a, b) => (b.success_rate_pct ?? -1) - (a.success_rate_pct ?? -1)],
  repairs: ['Most repairs', (a, b) => b.repairs_completed - a.repairs_completed],
  cost: ['Lowest average cost', (a, b) => (a.avg_total_cost ?? 1e9) - (b.avg_total_cost ?? 1e9)],
}
const stars = r => '★'.repeat(Math.round(r)) + '☆'.repeat(5 - Math.round(r))
const nice = d => { const t = new Date(d); return Number.isNaN(+t) ? d : t.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) }

export default function Shops() {
  const { data, error } = useLoad(async () => {
    const [perf, trust] = await Promise.all([api('/analytics/repairers'), api('/analytics/trust-audit')])
    const by = Object.fromEntries(trust.map(t => [t.repairer_id, t]))
    return perf.map(p => {
      const ext = by[p.repairer_id]?.external_signal || {}
      const exact = ext.latitude != null
      return { ...p, ext, exact, trust: by[p.repairer_id]?.trust_status, at: exact ? [ext.latitude, ext.longitude] : AREA[p.area] }
    })
  }, [])
  const [sort, setSort] = useState('google')
  const [sel, setSel] = useState(null)
  const shops = useMemo(() => (data ? [...data].sort(SORTS[sort][1]) : null), [data, sort])
  if (error) return <Msg error={error} />
  if (!shops) return <Loading />
  const pick = id => { setSel(id); document.getElementById(`shop-${id}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) }

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Repair shops in Bengaluru</h2>
          <p>See where each shop is, what people say on Google, and how its repairs went on RepairIQ.</p>
        </div>
        <label className="inline">Sort by
          <select value={sort} onChange={e => setSort(e.target.value)}>
            {Object.entries(SORTS).map(([k, [label]]) => <option key={k} value={k}>{label}</option>)}
          </select>
        </label>
      </div>
      <div className="shops">
        <ol className="shop-list">
          {shops.map((s, i) => <Shop key={s.repairer_id} s={s} n={i + 1} on={sel === s.repairer_id} onPick={() => setSel(s.repairer_id)} />)}
        </ol>
        <div className="map-box">
          <ShopMap shops={shops} sel={sel} onPick={pick} />
          <p className="mu">Solid pin: exact location. Dashed pin: only the area is known.</p>
        </div>
      </div>
    </div>
  )
}

function Shop({ s, n, on, onPick }) {
  const e = s.ext
  return (
    <li id={`shop-${s.repairer_id}`} className={'shop' + (on ? ' on' : '')}>
      <div className="shop-top">
        <div>
          <button className="shop-name" onClick={onPick}>{n}. {s.shop_name}</button>
          <div className="mu">{e.osm_address || `${s.area}, ${s.city}`}</div>
        </div>
        <div className="g-rating">
          {e.google_rating != null ? (
            <>
              <b>{Number(e.google_rating).toFixed(1)}</b>
              <span className="stars" aria-hidden="true">{stars(e.google_rating)}</span>
              <div className="mu">{e.google_review_count != null ? `${e.google_review_count.toLocaleString('en-IN')} Google reviews` : 'on Google'}</div>
            </>
          ) : <div className="mu">No Google rating added</div>}
        </div>
      </div>
      <div className="shop-facts">
        {s.repairs_completed > 0 ? (
          <><span>{s.repairs_completed} repairs on RepairIQ</span><span>{pct(s.success_rate_pct)} successful</span><span>{inr(s.avg_total_cost)} average</span><span>{s.avg_days} days</span></>
        ) : <span>New on RepairIQ, no completed repairs yet</span>}
      </div>
      <div className="tag-list">
        {e.osm_verified && <span className="chip ok">On OpenStreetMap</span>}
        {e.google_maps_url && <a className="tag-chip" href={e.google_maps_url} target="_blank" rel="noreferrer">Google Maps</a>}
        {e.osm_website && <a className="tag-chip" href={e.osm_website} target="_blank" rel="noreferrer">Website</a>}
        {e.google_checked_on && <span className="mu">Rating checked {nice(e.google_checked_on)}</span>}
      </div>
    </li>
  )
}

function ShopMap({ shops, sel, onPick }) {
  const box = useRef(null)
  const map = useRef(null)
  const layer = useRef(null)
  const pick = useRef(onPick)
  pick.current = onPick
  useEffect(() => {
    const m = L.map(box.current, { scrollWheelZoom: false }).setView([12.94, 77.63], 11)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '© OpenStreetMap contributors' }).addTo(m)
    layer.current = L.layerGroup().addTo(m)
    map.current = m
    return () => m.remove()
  }, [])
  useEffect(() => {
    const pts = shops.filter(s => s.at).map(s => s.at)
    if (pts.length) map.current.fitBounds(pts, { padding: [40, 40] })
  }, [shops])
  useEffect(() => {
    layer.current.clearLayers()
    const seen = {}
    shops.forEach((s, i) => {
      if (!s.at) return
      const k = s.at.join(), shift = (seen[k] = (seen[k] ?? -1) + 1)       // shops that share an area centre sit side by side
      const icon = L.divIcon({ className: '', iconSize: [30, 30], html: `<div class="pin${s.exact ? '' : ' approx'}${sel === s.repairer_id ? ' on' : ''}">${i + 1}</div>` })
      L.marker([s.at[0], s.at[1] + shift * 0.006], { icon, title: s.shop_name, alt: s.shop_name, zIndexOffset: sel === s.repairer_id ? 1000 : 0 })
        .on('click', () => pick.current(s.repairer_id)).addTo(layer.current)
    })
    const chosen = shops.find(s => s.repairer_id === sel)
    if (chosen?.at) map.current.panTo(chosen.at)
  }, [shops, sel])
  return <div ref={box} className="map" role="region" aria-label="Map of repair shops" />
}
