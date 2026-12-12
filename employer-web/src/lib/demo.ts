import { useEffect, useRef, useSyncExternalStore } from 'react'

/**
 * Dev Mode: one-tap demo accounts and job texts for showing the site.
 * Off by default, so a normal visitor never sees any of it. The choice is kept per browser.
 *
 * A fill is kept in sessionStorage, not in memory, so it survives the page reload
 * that logging out causes. The form that matches it takes it once, on mount or when it arrives.
 */
const MODE_KEY = 'kaam-dev-mode'
const FILL_KEY = 'kaam-demo-fill'
const EVT = 'kaam-demo-fill'
const MODE_EVT = 'kaam-dev-mode'

export type DemoForm = 'login' | 'register' | 'job'
type Fill = { form: DemoForm; values: Record<string, unknown> }

export function useDevMode(): [boolean, (on: boolean) => void] {
  const on = useSyncExternalStore(
    (cb) => { window.addEventListener(MODE_EVT, cb); window.addEventListener('storage', cb); return () => { window.removeEventListener(MODE_EVT, cb); window.removeEventListener('storage', cb) } },
    () => localStorage.getItem(MODE_KEY) === '1',
  )
  const set = (v: boolean) => {
    if (v) localStorage.setItem(MODE_KEY, '1'); else localStorage.removeItem(MODE_KEY)
    window.dispatchEvent(new Event(MODE_EVT))
  }
  return [on, set]
}

export function sendDemoFill(form: DemoForm, values: Record<string, unknown>) {
  sessionStorage.setItem(FILL_KEY, JSON.stringify({ form, values } satisfies Fill))
  window.dispatchEvent(new Event(EVT))
}

/** Call in a form. `apply` gets the values when a fill for this form is waiting. */
export function useDemoFill(form: DemoForm, apply: (values: Record<string, unknown>) => void) {
  const applyRef = useRef(apply)
  useEffect(() => { applyRef.current = apply })
  useEffect(() => {
    const take = () => {
      const raw = sessionStorage.getItem(FILL_KEY)
      if (!raw) return
      const fill = JSON.parse(raw) as Fill
      if (fill.form !== form) return
      sessionStorage.removeItem(FILL_KEY)
      applyRef.current(fill.values)
    }
    take()
    window.addEventListener(EVT, take)
    return () => window.removeEventListener(EVT, take)
  }, [form])
}

export const DEMO_PASSWORD = 'demo1234'

export const DEMO_ACCOUNTS = [
  // Employers who hire rural youth first: long-term jobs with training, no experience needed.
  { email: 'annapurna@demo.example', name: 'Annapurna Mart', note: 'Hires youth' },
  { email: 'sundar@demo.example', name: 'Sundar Silai & Beauty', note: 'Hires youth' },
  { email: 'sharma@demo.example', name: 'Sharma Builders', note: 'Employer' },
  { email: 'greenvalley@demo.example', name: 'Green Valley Farms', note: 'Employer' },
  { email: 'admin@kaamline.demo', name: 'Admin', note: 'Staff' },
] as const

const inDays = (n: number) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }

const base = { openings: 3, daily_wage: 500, pay_cycle: 'weekly', hours_per_day: 8, days_per_week: 6, end_date: '', benefits: ['food'], pincode: '999001',
  pay_unit: 'day', monthly_salary: undefined, job_length: 'short', payment_method: 'upi', training_given: false, pf_esi: false }

/** Job texts with a known result. 999001 is Rampur, where the demo workers live. */
export const DEMO_JOBS = [
  {
    id: 'honest', label: 'Honest job', result: 'Publishes, 3 workers alerted',
    values: () => ({ ...base, category: 'construction', title: 'Mason helper', start_date: inDays(1), apply_by: inDays(0),
      description: 'Help our masons build a house near the temple road. Lunch is given at the site.' }),
  },
  {
    id: 'longterm', label: 'Long-term salaried job', result: 'Publishes; Rs 12000/month, training given',
    values: () => ({ ...base, category: 'shop', title: 'Shop assistant', start_date: inDays(7), apply_by: inDays(5),
      pay_unit: 'month', daily_wage: undefined, monthly_salary: 12000, pay_cycle: 'monthly', job_length: 'long_term',
      payment_method: 'bank', training_given: true, pf_esi: true, benefits: [], openings: 2,
      description: 'Help customers and keep the shelves in order at our grocery shop. We will train you. Freshers welcome.' }),
  },
  {
    id: 'fee', label: 'Fee scam', result: 'Blocked: asks workers for money',
    values: () => ({ ...base, category: 'other', title: 'Easy job', start_date: inDays(1), apply_by: inDays(0), benefits: [],
      description: 'Pay ₹500 registration fee to join. WhatsApp me.' }),
  },
  {
    id: 'bengali', label: 'Bengali fee scam', result: 'Blocked by Sarvam',
    values: () => ({ ...base, category: 'factory', title: 'Factory helper', start_date: inDays(2), apply_by: inDays(1), benefits: [],
      description: 'কাজে যোগ দিতে ৫০০ টাকা রেজিস্ট্রেশন ফি জমা দিন।' }),
  },
] as const

export function newEmployerValues() {
  const n = Math.floor(1000 + Math.random() * 9000)
  return {
    business_name: `Verma Farms ${n}`, contact_name: 'Sunita Verma',
    phone: `98${String(Math.floor(Math.random() * 1e8)).padStart(8, '0')}`,
    email: `verma${n}@demo.example`, password: DEMO_PASSWORD,
  }
}
