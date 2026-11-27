import { useState } from 'react'
import { api } from '../api'
import { Field, Msg, useAction, useCatalog } from '../ui'

export default function Login({ onLogin }) {
  const [role, setRole] = useState('customer')
  const [reg, setReg] = useState(false)
  const [v, setV] = useState({ name: '', phone: '', email: '', password: '', location_id: '1', shop_name: '', specialization: 'Smartphone', experience_years: '1' })
  const cat = useCatalog()
  const act = useAction()
  const set = k => e => setV({ ...v, [k]: e.target.value })
  const rep = role === 'repairer'

  const submit = async e => {
    e.preventDefault()
    const out = await act.run(() => reg
      ? api(`/auth/register/${role}`, { method: 'POST', body: {
          name: v.name, phone: v.phone, email: v.email, password: v.password, location_id: +v.location_id,
          ...(rep ? { shop_name: v.shop_name, specialization: v.specialization, experience_years: +v.experience_years } : {}) } })
      : api('/auth/login', { method: 'POST', body: { role, email: v.email, password: v.password } }))
    if (out) onLogin(out)
  }

  return (
    <div className="auth">
      <h1>RepairIQ</h1>
      <p className="mu">Repair History &amp; Service Intelligence</p>
      <div className="seg" role="group" aria-label="Account type">
        {['customer', 'repairer'].map(r => (
          <button key={r} type="button" className={role === r ? 'on' : ''} onClick={() => { setRole(r); act.run(async () => {}) }}>
            {r === 'customer' ? 'Customer' : 'Repairer'}
          </button>
        ))}
      </div>
      <form className="card" onSubmit={submit}>
        <h2>{reg ? 'Register' : 'Log in'} as {role}</h2>
        <div className="stack">
          {reg && <Field label={rep ? 'Technician name' : 'Full name'}><input value={v.name} onChange={set('name')} required /></Field>}
          {reg && rep && <Field label="Shop name"><input value={v.shop_name} onChange={set('shop_name')} required /></Field>}
          {reg && <Field label="Phone"><input value={v.phone} onChange={set('phone')} minLength={7} required /></Field>}
          <Field label="Email"><input type="email" value={v.email} onChange={set('email')} required /></Field>
          <Field label="Password"><input type="password" value={v.password} onChange={set('password')} minLength={reg ? 6 : 1} required /></Field>
          {reg && (
            <Field label="Location">
              <select value={v.location_id} onChange={set('location_id')}>
                {(cat.data?.locations || []).map(l => <option key={l.location_id} value={l.location_id}>{l.area}, {l.city}</option>)}
              </select>
            </Field>
          )}
          {reg && rep && (
            <>
              <Field label="Specialization">
                <select value={v.specialization} onChange={set('specialization')}>{['Smartphone', 'Laptop', 'Both'].map(s => <option key={s}>{s}</option>)}</select>
              </Field>
              <Field label="Experience (years)"><input type="number" min="0" value={v.experience_years} onChange={set('experience_years')} /></Field>
            </>
          )}
        </div>
        <Msg error={act.error || cat.error} />
        <button className="btn" disabled={act.busy}>{reg ? 'Create account' : 'Log in'}</button>
        <button type="button" className="btn ghost" onClick={() => setReg(!reg)}>{reg ? 'I already have an account' : 'New here? Register'}</button>
      </form>
      {!reg && <p className="mu">Demo ({role}): {rep ? 'fixit@demo.com' : 'customer@demo.com'} / demo123</p>}
    </div>
  )
}
