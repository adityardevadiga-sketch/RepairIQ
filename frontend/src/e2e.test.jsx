// End-to-end test of the whole UI against a RUNNING API (http://localhost:8000) and the seeded database.
// It walks one repair through all roles. It creates one request whose serial number is SN-UI-TEST
// (remove it afterwards with db/cleanup_test_data.sql).   Run:  npm test
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import App from './App'

const T = { timeout: 15000 }
const desc = `UI test: screen cracked after a fall ${Date.now()}`


async function logIn(user, role, email) {
  await user.click(screen.getByRole('button', { name: role === 'customer' ? 'Customer' : 'Repairer' }))
  await user.type(screen.getByLabelText('Email'), email)
  await user.type(screen.getByLabelText('Password'), 'demo123')
  await user.click(screen.getByRole('button', { name: 'Log in' }))
  await screen.findByRole('button', { name: 'Log out' }, T)
}
const logOut = async user => { await user.click(screen.getByRole('button', { name: 'Log out' })); await screen.findByText('Repair History & Service Intelligence', {}, T) }
const openRequest = async user => { await user.click(await screen.findByText(desc, {}, T)) }

test('login errors are shown', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.type(screen.getByLabelText('Email'), 'customer@demo.com')
  await user.type(screen.getByLabelText('Password'), 'wrong-password')
  await user.click(screen.getByRole('button', { name: 'Log in' }))
  expect(await screen.findByRole('alert', {}, T)).toHaveTextContent('Incorrect email or password')
})

test('a repair goes from request to feedback through both roles', async () => {
  const user = userEvent.setup()
  const { unmount } = render(<App />)

  // customer: create a request and choose FixIt Hub from the ranking
  await logIn(user, 'customer', 'customer@demo.com')
  await screen.findByRole('option', { name: /Galaxy S23/ }, T)
  await user.selectOptions(screen.getByLabelText('Device model'), screen.getByRole('option', { name: /Galaxy S23/ }))
  await user.selectOptions(screen.getByLabelText('Fault you noticed'), screen.getByRole('option', { name: /Cracked screen/ }))
  await user.type(screen.getByLabelText('Device serial number (optional)'), 'SN-UI-TEST')
  await user.type(screen.getByLabelText('Problem description'), desc)
  await user.click(screen.getByRole('button', { name: 'Submit request' }))
  await screen.findByText('Choose a repairer', {}, T)
  expect(await screen.findByText(/typical cost is/, {}, T)).toBeInTheDocument()
  const row = (await screen.findByText(/iFix India \(Koramangala\)/, {}, T)).closest('tr')
  await user.click(within(row).getByRole('button', { name: 'Select' }))
  await screen.findByText('Chosen', {}, T)
  await screen.findByText('Repairer: iFix India (Koramangala)', {}, T)
  await logOut(user)

  // repairer: dashboard, then diagnose
  await logIn(user, 'repairer', 'fixit@demo.com')
  expect(await screen.findByText('Revenue collected', {}, T)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Requests' }))
  await openRequest(user)
  await user.type(await screen.findByLabelText('Estimated cost (₹)', {}, T), '4200')
  await user.type(screen.getByLabelText('Findings'), 'Display panel cracked, replacement needed')
  await user.click(screen.getByRole('button', { name: 'Send diagnosis' }))
  await screen.findByText(/Waiting for the customer/, {}, T)
  await logOut(user)

  // customer approves
  await logIn(user, 'customer', 'customer@demo.com')
  await user.click(screen.getByRole('button', { name: 'My requests' }))
  await openRequest(user)
  await user.click(await screen.findByRole('button', { name: 'Approve estimate' }, T))
  await screen.findByText(/Estimate approved/, {}, T)
  await logOut(user)

  // repairer: start, add a part, complete with warranty
  await logIn(user, 'repairer', 'fixit@demo.com')
  await user.click(screen.getByRole('button', { name: 'Requests' }))
  await openRequest(user)
  const labour = await screen.findByLabelText('Labour cost (₹)', {}, T)
  await user.clear(labour); await user.type(labour, '600')
  await user.click(screen.getByRole('button', { name: 'Start repair' }))
  await screen.findByRole('heading', { name: 'Parts used' }, T)
  expect((await screen.findAllByRole('option', { name: /stock/ }, T)).length).toBeGreaterThan(0)
  await user.click(screen.getByRole('button', { name: 'Add part' }))
  await screen.findByRole('button', { name: 'Remove' }, T)
  await user.click(screen.getByRole('button', { name: 'Complete repair' }))
  await screen.findByText(/Warranty: 90 days/, {}, T)
  await logOut(user)

  // customer: feedback
  await logIn(user, 'customer', 'customer@demo.com')
  await user.click(screen.getByRole('button', { name: 'My requests' }))
  await openRequest(user)
  await user.type(await screen.findByLabelText('Comments', {}, T), 'Quick and clean job.')
  await user.click(screen.getByRole('button', { name: 'Submit feedback' }))
  expect(await screen.findByLabelText('5 out of 5', {}, T)).toBeInTheDocument()
  expect(screen.getByText(/Quick and clean job/)).toBeInTheDocument()
  unmount()
})

test('insights and inventory pages load', async () => {
  const user = userEvent.setup()
  render(<App />)
  await logIn(user, 'repairer', 'fixit@demo.com')
  await user.click(screen.getByRole('button', { name: 'Inventory' }))
  expect(await screen.findByRole('heading', { name: /Your stock/ }, T)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Insights' }))
  expect(await screen.findByText('Cost estimator', {}, T)).toBeInTheDocument()
  expect(await screen.findByText(/Spare part usage/, {}, T)).toBeInTheDocument()
  expect(await screen.findByText('Most common failures', {}, T)).toBeInTheDocument()
})
