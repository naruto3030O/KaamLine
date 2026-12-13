import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

/**
 * Languages for the employer website. Admin pages (Kaam Line staff) stay in English.
 * English lives here; every other language is a file in src/locales typed against it.
 * The translations should be checked by native speakers before launch.
 */
const en = {
  // common
  appName: 'Kaam Line',
  payUnitQ: "Is the pay per day or per month?",
  payUnitDay: "Per day",
  payUnitMonth: "Per month",
  monthlySalary: "Monthly salary (₹)",
  monthlySalaryHint: "About ₹{day} for each working day.",
  monthlySalaryHintEmpty: "Whole rupees per month.",
  errSalaryReq: "Enter the monthly salary in rupees",
  errSalaryMin: "At least ₹1,000 a month",
  jobLengthQ: "How long is the job?",
  'len.short': "A few days",
  'len.seasonal': "Seasonal (1–3 months)",
  'len.long_term': "Long-term (no end date)",
  paymentMethodQ: "How will you pay the worker?",
  paymentMethodHint: "UPI or bank transfer keeps a record of every payment. It protects you and the worker if there is ever a dispute.",
  'pm.cash': "Cash",
  'pm.upi': "UPI",
  'pm.bank': "Bank transfer",
  errPaymentMethod: "Choose how you will pay",
  trainingGiven: "Training given",
  pfEsi: "PF / ESI provided",
  rowPay: "Pay",
  rowPayMonth: "₹{salary} a month (about ₹{day} a working day), paid monthly",
  rowLength: "Job length",
  rowPayment: "Paid by",
  rowExtras: "Also",
  rowFrom: "From {start}, long-term",
  metaMonth: "₹{salary}/month",
  agreedMonthlySalary: "Agreed monthly salary (₹)",
  agreedSalaryHint: "Cannot be below the posted ₹{salary} a month. The worker gets this as an SMS receipt.",
  agreedSalaryBody: "₹{salary} a month. The worker has this in an SMS receipt.",
  serverWaking: "Waking up the server. The first visit after a break can take up to a minute.",
  applyBy: "Last day to apply",
  applyByHint: "Workers can apply until the end of this day. It must be before the start date.",
  errApplyBy: "Choose the last day to apply",
  errApplyByPast: "The last day to apply cannot be in the past",
  errApplyByAfterStart: "Must be before the start date",
  rowApplyBy: "Last day to apply",
  applyOpenUntil: "Workers can apply until {date}. After that, you can still invite and hire those who applied.",
  applyClosed: "Applications closed on {date}. You can still invite and hire the workers who applied.",
  pillApplyClosed: "Applications closed",
  metaApplyBy: "Apply by {date}",
  trustBlockedTitle: "You cannot post jobs right now",
  trustBlockedBody: "Your trust score is {score}. You need 60 or more to post a job. It goes up again when a Kaam Line admin resolves the complaints.",
  trustRule: "Workers see this score in every job SMS. Below 60 you cannot post jobs.",
  'err.TRUST_TOO_LOW': "Your trust score is below 60, so you cannot post jobs right now.",
  'err.APPLY_BY_PASSED': "The last day to apply has passed. Post the job again with a later date.",
  logIn: 'Log in', logOut: 'Log out', goToDashboard: 'Go to dashboard',
  loadingAccount: 'Loading your account…', tryAgain: 'Try again', cancel: 'Cancel', back: 'Back', next: 'Next',
  optional: '(optional)', all: 'All', none: 'None', perDay: 'day', jobCode: 'Job {code}',
  genericError: 'Something went wrong. Please try again.',
  networkError: 'Cannot reach the server. Check your connection and try again.',
  language: 'Language', chooseLanguage: 'Choose a language',
  // navigation
  navDashboard: 'Dashboard', navPostJob: 'Post a job', navMyJobs: 'My jobs', navApplicants: 'Applicants', navComplaints: 'Complaints',
  navAdmin: 'Admin', mainNavigation: 'Main navigation', openMenu: 'Open menu', closeMenu: 'Close menu',
  // landing
  
  landingSub: 'Kaam Line is a free job line for rural youth that works on any phone. You post a job here; matching workers nearby get it by SMS and reply with one key.',
  landingCtaPost: 'Post your first job', landingCtaHave: 'I already have an account',
  howTitle: 'How it works',
  step1Title: 'Post your job', step1Body: 'Tell us the work, daily wage, place and dates. It takes about three minutes.',
  step2Title: 'We check it', step2Body: 'Every listing is checked for scams and unfair terms before any worker sees it.',
  step3Title: 'Nearby workers get an SMS', step3Body: 'Only workers close to you, for your type of work, who accept your wage.',
  step4Title: 'You meet those who say yes', step4Body: "A worker's phone number reaches you only after they agree to share it.",
  scamTitle: 'How to spot a scam',
  scam1: 'Kaam Line never asks a worker for money: no fee, deposit or registration charge.',
  scam2: 'Listings that ask workers to pay, or to WhatsApp a stranger, are blocked.',
  scam3: 'If someone claiming to be Kaam Line asks for money, it is not us. Workers can report it by replying 0.',
  kaamlineNumber: 'Kaam Line number:', 
  footer: 'Kaam Line prototype. Telephone and SMS are simulated in this demo.',
  // signup / login
  
  businessName: 'Business name', 
  mobile: 'Mobile number', email: 'Email',
  password: 'Password', 
  udyam: 'Udyam or GST number', udyamHint: 'Adding it helps us verify your business faster.',
  createAccount: 'Create account', creatingAccount: 'Creating account…', alreadyRegistered: 'Already registered?',
  errBusiness: 'Enter your business name', errContact: 'Enter your name',
  errPhone: 'Enter a valid 10-digit mobile number', errEmail: 'Enter a valid email address',
  errPwMin: 'Use at least 8 characters', errPwMax: 'Use at most 64 characters', errPwBytes: 'Too long. Use a shorter password',
  errPwEmpty: 'Enter your password',
  loggingIn: 'Logging in…', newHere: 'New here?', 
  // redesigned landing + popups
  navHelp: 'Help', navHow: 'How it works', close: 'Close',
  heroTitle: 'Hire reliable workers', heroTitle2: 'Simple & fast',
  workersAcross: 'Rural workers across India',
  tradeElectrician: 'Electrician', tradeHousekeeper: 'Housekeeper', tradeFactory: 'Factory work', tradeTailor: 'Tailor',
  tradeFarm: 'Farm work', tradeConstruction: 'Construction', tradeDriver: 'Driver', tradeMore: 'And many more…',
  demoNumberNote: 'Demo number, free to call',
  tryPhoneSim: 'Try it as a worker: open the phone simulator',
  loginTitle: 'Log in', loginWelcome: 'Welcome back. Log in to manage your jobs.',
  registerTitle: 'Register', registerCta: 'Register',
  registerSub: 'Free for you and for workers. Post your first job right after.',
  yourName: 'Your name', businessNameEg: 'For example, Sharma Builders',
  passwordHintShort: 'At least 8 characters', addUdyam: 'Add GST or Udyam number',
  showPassword: 'Show password', hidePassword: 'Hide password',
  trustHelpShort: 'Finished jobs raise it. Complaints from workers lower it.',
  // dashboard
  hello: 'Hello, {name}', summary: 'Summary', noDataYet: 'No data yet',
  statOpenJobs: 'Open jobs', 
  statNewApplicants: 'New applicants', 
  statScreenings: 'Screenings this week', 
  statComplaints: 'Open complaints', 
  trustTitle: 'Trust score',
  verificationTitle: 'Verification',
  verPending: 'Verification pending', verPendingBody: 'An admin will check your business. You can post jobs meanwhile; unverified employers get a stricter scam check.',
  verVerified: 'Verified employer', verVerifiedBody: 'Your business has been verified.',
  verSuspended: 'Account suspended', verSuspendedBody: 'Your account is suspended after worker complaints. Contact Kaam Line support.',
  noJobsTitle: 'No jobs yet', noJobsBody: 'Post your first job and we will alert matching workers near you.',
  // post a job
  postJobTitle: 'Post a job', progress: 'Progress', stepOf: 'Step {n} of 3',
  stepWork: 'The work', stepPay: 'Pay and hours', stepPlace: 'Location and preview',
  typeOfWork: 'Type of work', choose: 'Choose…',
  jobTitle: 'Job title', jobTitleHint: 'Short, like “Mason helper”. Workers see this in the SMS.',
  whatWork: 'What will the worker do?', whatWorkHint: 'Never ask workers for money, and do not add phone numbers or links.',
  workersNeeded: 'Workers needed',
  dailyWage: 'Daily wage (₹)', dailyWageHint: 'Whole rupees per day.', payCycleQ: 'How often do you pay?',
  hoursPerDay: 'Hours per day', daysPerWeek: 'Days per week', startDate: 'Start date', endDate: 'End date',
  benefitsProvided: 'Benefits provided', whereWork: 'Where is the work?',
  smsWorkersGet: 'SMS workers will receive', smsChoose: 'Choose a location to see the message.',
  smsPreparing: 'Preparing preview…', smsError: 'Could not build the preview. Go back and check your answers.',
  smsNote: 'The distance is worked out for each worker (5.5 km is an example). The real 4-digit job code is assigned when you save.',
  saveDraft: 'Save as draft', saving: 'Saving…',
  errCategory: 'Choose the type of work', errTitleMin: 'Title needs at least 3 characters', errTitleMax: 'Keep the title under 80 characters',
  errDescMin: 'Describe the work in at least 10 characters', errDescMax: 'Keep it under 1000 characters',
  errOpeningsReq: 'Enter how many workers you need', errWhole: 'Whole numbers only', errOpeningsMin: 'At least 1', errOpeningsMax: 'At most 500',
  errWageReq: 'Enter the daily wage in rupees', errWageWhole: 'Whole rupees only', errWageMin: 'Wage must be more than 0',
  errPay: 'Choose how often you pay', errHoursReq: 'Enter hours per day', errHoursMin: 'More than 0 hours', errHoursMax: 'At most 12 hours',
  errDaysReq: 'Enter days per week', errDaysWhole: 'Whole days only', errDaysMin: 'At least 1 day', errDaysMax: 'At most 6 days',
  errStart: 'Choose a start date', errStartPast: 'Start date cannot be in the past', errEndBefore: 'End date cannot be before the start date',
  errPin: 'Choose the work location from the list',
  pinPlaceholder: "Type a PIN code or area, e.g. 110030 or Mehrauli", pinDemo: "Any Indian PIN code or area. Demo workers live at 999001 (Rampur). Places from",
  pinMatches: 'Matching locations', pinLoadError: 'Could not load locations. Try again.', pinNone: 'No location found for “{q}”.',
  mapOf: 'Map showing {place}',
  // my jobs / job detail
  myJobsTitle: 'My jobs', loadingJobs: 'Loading your jobs…', jobsLoadError: 'Could not load your jobs.',
  jobsEmptyBody: 'Your posted jobs will appear here.', postFirstJob: 'Post your first job',
  hiringFunnel: 'Hiring funnel', fAlerted: 'Alerted', fApplied: 'Applied', fScreening: 'Screening', fHired: 'Hired',
  loadingJob: 'Loading job…', jobNotFound: 'This job was not found.', jobLoadError: 'Could not load this job.', backToJobs: 'Back to my jobs',
  rowWorkers: 'Workers needed', rowWage: 'Daily wage', rowWageValue: '₹{wage}, paid {cycle}', rowHours: 'Hours',
  rowHoursValue: '{h} hours a day, {d} days a week', rowDates: 'Dates', rowDatesTo: '{start} to {end}', rowNoEnd: '{start} (no end date)',
  rowBenefits: 'Benefits', rowLocation: 'Location',
  draftNote: 'This is a draft. Workers are not alerted until you check and publish it.',
  checkPublish: 'Check and publish', checking: 'Checking…', seeApplicants: 'See applicants',
  closeTitle: 'Close this job',
  closeBody: 'Stops new alerts. Workers who applied or were invited and are still waiting get an SMS that the job is closed. Hired workers are not affected.',
  closeJob: 'Close job', closeConfirm: 'Yes, close the job', closing: 'Closing…',
  smsWithCode: 'SMS workers will receive (job code {code})',
  // check result
  checkResult: 'Check result',
  crPublished: 'Published', crPublishedBody: 'Your job passed the check.',
  crReview: 'Under review', crReviewBody: 'A Kaam Line admin will look at this job before workers see it. The result will appear here.',
  crRejected: 'Rejected', crRejectedBody: 'This job cannot be published. To post it, fix the problems below and create a new job.',
  crClosed: 'Closed', crClosedBody: 'This job is closed.',
  crNotes: 'Notes from the check', crWhy: 'Why', crAlerted: 'Workers alerted:', 
  // applicants
  applicantsTitle: 'Applicants',
  applicantsSub: 'Workers who said yes to your jobs. A phone number is shown only after you invite a worker for screening.',
  fJob: 'Job', allJobs: 'All jobs', fStatus: 'Status',
  loadingApplicants: 'Loading applicants…', applicantsError: 'Could not load applicants.',
  noApplicants: 'No applicants yet', noApplicantsFiltered: 'No applicants match these filters.',
  noApplicantsBody: 'When a worker replies 1 to your job SMS, they appear here.',
  worker: 'Worker', itiVerified: 'ITI verified', noVillage: 'Village not given', kmAway: '{km} km away',
  forJob: 'For: {title} (Job {code})', skills: 'Skills', whyMatched: 'Why matched:',
  phoneHidden: 'Phone number is hidden until you invite this worker for screening.',
  screeningLabel: 'Screening:', screeningWhere: '{when} IST at {place}', willCome: 'Worker will come', waitingReply: 'Waiting for worker’s reply',
  agreedWage: 'Agreed wage:', agreedWageBody: '₹{wage}/day. The worker has this in an SMS receipt.',
  whenIndia: 'Date and time (India time)', place: 'Place', placeHint: 'Where the worker should come, e.g. “Site office, Rampur”.',
  inviteNote: 'The worker gets an SMS with this. Their phone number becomes visible to you.',
  sendInvite: 'Send invitation', sending: 'Sending…',
  agreedDailyWage: 'Agreed daily wage (₹)', agreedWageHint: 'Cannot be below the posted wage of ₹{wage}. The worker gets this as an SMS receipt.',
  confirmHire: 'Confirm hire', hiring: 'Hiring…',
  actInvite: 'Invite for screening', actHire: 'Hire', actReschedule: 'Reschedule', actReject: 'Reject', rejecting: 'Rejecting…',
  actFinish: 'Mark work finished', actLeftEarly: 'Worker left early',
  // complaints
  complaintsTitle: 'Complaints',
  complaintsSub: 'What workers reported about your jobs. Open complaints lower your trust score until an admin resolves them.',
  suspendedTitle: 'Your account is suspended',
  suspendedBody: 'Two different workers reported money problems. Your jobs are closed. Reply to the complaints below; an admin will review your account.',
  loadingComplaints: 'Loading complaints…', complaintsError: 'Could not load complaints.',
  noComplaints: 'No complaints', noComplaintsBody: 'Nothing has been reported about your jobs.',
  noDetails: 'The worker did not add details.', nameHidden: "The worker's name is not shared with employers.",
  yourReply: 'Your reply', reply: 'Reply', updateReply: 'Update your reply', replyHint: 'A Kaam Line admin reads your reply.', sendReply: 'Send reply',
  // labels
  'cat.farm': 'Farm work', 'cat.construction': 'Construction', 'cat.factory': 'Factory', 'cat.shop': 'Shop', 'cat.delivery': 'Delivery',
  'cat.driving': 'Driving', 'cat.electrical': 'Electrical', 'cat.plumbing': 'Plumbing', 'cat.tailoring': 'Tailoring',
  'cat.domestic': 'Domestic work', 'cat.other': 'Other',
  'pay.daily': 'Daily', 'pay.weekly': 'Weekly', 'pay.monthly': 'Monthly',
  'ben.food': 'Food', 'ben.stay': 'Stay', 'ben.transport': 'Transport',
  'job.draft': 'Draft', 'job.in_review': 'Under review', 'job.published': 'Published', 'job.rejected': 'Rejected', 'job.closed': 'Closed',
  'app.applied': 'Applied', 'app.screening': 'Invited for screening', 'app.hired': 'Hired', 'app.rejected': 'Rejected',
  'app.withdrawn': 'Worker withdrew', 'app.completed': 'Work finished', 'app.left_early': 'Left early',
  'kind.paid_less': 'Paid less than promised', 'kind.not_paid': 'Not paid', 'kind.unsafe': 'Unsafe work',
  'kind.asked_money': 'Asked the worker for money', 'kind.other': 'Other problem',
  'cst.open': 'Open', 'cst.resolved': 'Resolved', 'cst.dismissed': 'Dismissed',
  // server error codes (fallback: the server's English message)
  'err.INVALID_CREDENTIALS': 'Email or password is incorrect.', 'err.EMAIL_TAKEN': 'An account with this email already exists.',
  'err.PHONE_TAKEN': 'An account with this phone number already exists.', 'err.RATE_LIMITED': 'Too many attempts. Please wait a minute and try again.',
  'err.EMPLOYER_SUSPENDED': 'Your account is suspended.', 'err.OPENINGS_FILLED': 'All openings for this job are filled.',
  'err.WAGE_BELOW_POSTED': 'The agreed wage cannot be below the posted wage.', 'err.VALIDATION': '{message}',
}

export type MsgKey = keyof typeof en

/** The languages Sarvam handles, each named in its own script. Odia is 'or' (ISO 639-1); Sarvam calls it od-IN. */
export const LANGUAGES = [
  { code: 'en', name: 'English', english: 'English' },
  { code: 'hi', name: 'हिन्दी', english: 'Hindi' },
  { code: 'bn', name: 'বাংলা', english: 'Bengali' },
  { code: 'mr', name: 'मराठी', english: 'Marathi' },
  { code: 'te', name: 'తెలుగు', english: 'Telugu' },
  { code: 'ta', name: 'தமிழ்', english: 'Tamil' },
  { code: 'gu', name: 'ગુજરાતી', english: 'Gujarati' },
  { code: 'kn', name: 'ಕನ್ನಡ', english: 'Kannada' },
  { code: 'ml', name: 'മലയാളം', english: 'Malayalam' },
  { code: 'pa', name: 'ਪੰਜਾਬੀ', english: 'Punjabi' },
  { code: 'or', name: 'ଓଡ଼ିଆ', english: 'Odia' },
] as const
export type Lang = (typeof LANGUAGES)[number]['code']

/** One translation. `msgs` is typed against English, so a missing string is a build error. */
export type Locale = {
  msgs: Record<MsgKey, string>
  /** Listing-check reasons arrive from the server in English; known ones are translated. */
  reasons: Record<string, string>
  /** Replaces the start of "Rejected by Kaam Line admin: …". */
  adminRejected: string
}

const STORE = 'kaamline_lang'
const isLang = (v: string | null): v is Lang => LANGUAGES.some((l) => l.code === v)
// Each language is its own small file, loaded only when someone picks it.
const loaders = import.meta.glob<{ default: Locale }>('../locales/*.ts')
const loaded: Partial<Record<Lang, Locale>> = {}
const load = async (l: Lang) => {
  if (l === 'en' || loaded[l]) return
  loaded[l] = (await loaders[`../locales/${l}.ts`]()).default
}

type I18n = { lang: Lang; setLang: (l: Lang) => void; t: (key: MsgKey, vars?: Record<string, string | number>) => string; reason: (r: string) => string }
const Ctx = createContext<I18n | null>(null)

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => { const v = localStorage.getItem(STORE); return isLang(v) ? v : 'en' })
  // English shows until the file arrives (a few milliseconds), so the page never waits blank.
  const [ready, setReady] = useState<Lang>('en')
  useEffect(() => {
    let live = true
    load(lang).then(() => { if (live) setReady(lang) }, () => { if (live) setReady('en') })
    return () => { live = false }
  }, [lang])
  useEffect(() => { document.documentElement.lang = ready }, [ready])
  const setLang = useCallback((l: Lang) => { localStorage.setItem(STORE, l); setLangState(l) }, [])
  const value = useMemo<I18n>(() => {
    const loc = ready === 'en' ? undefined : loaded[ready]
    return {
      lang: ready, setLang,
      t: (key, vars) => (loc?.msgs[key] ?? en[key]).replace(/\{(\w+)\}/g, (_, k) => String(vars?.[k] ?? `{${k}}`)),
      reason: (r) => {
        if (!loc) return r
        if (r.startsWith('Rejected by Kaam Line admin')) return loc.adminRejected + r.slice('Rejected by Kaam Line admin'.length)
        return loc.reasons[r] ?? r
      },
    }
  }, [ready, setLang])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useI18n() {
  const c = useContext(Ctx)
  if (!c) throw new Error('useI18n outside LanguageProvider')
  return c
}

/** Message for an error from api(): translated for known codes, else the server's message. */
export function useErrorText() {
  const { t } = useI18n()
  return (e: unknown) => {
    const err = e as { code?: string; message?: string } | null
    if (!err?.code) return t('genericError')
    if (err.code === 'NETWORK') return t('networkError')
    const key = `err.${err.code}` as MsgKey
    return key in en ? t(key, { message: err.message ?? '' }) : (err.message ?? t('genericError'))
  }
}
