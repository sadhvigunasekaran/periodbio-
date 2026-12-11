import { useState, type FormEvent } from 'react';
import { ArrowRight, ShieldCheck, Sparkles, Activity } from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { useAuth } from '../context/AuthContext';
import { getLocalTodayIso } from '../lib/date';

export function AuthPage() {
  const { signIn, signUp, authMode, sessionNotice, clearSessionNotice } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [lastPeriodDate, setLastPeriodDate] = useState(() => getLocalTodayIso());
  const [cycleLength, setCycleLength] = useState(28);
  const [error, setError] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const todayIso = getLocalTodayIso();

  function switchMode(nextMode: 'login' | 'register') {
    if (nextMode === mode) return;
    setMode(nextMode);
    setError(null);
    setInfoMsg(null);
    clearSessionNotice();
    setFullName('');
    setEmail('');
    setPassword('');
    setLastPeriodDate(getLocalTodayIso());
    setCycleLength(28);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setInfoMsg(null);
    clearSessionNotice();
    setSubmitting(true);

    try {
      if (mode === 'login') {
        const res = await signIn(email.trim(), password);
        if (res.error) setError(res.error);
      } else {
        if (fullName.trim().length < 1) {
          setError('Please enter your name.');
          return;
        }
        if (password.length < 8) {
          setError('Please use a password with at least 8 characters.');
          return;
        }
        const res = await signUp({
          fullName: fullName.trim(),
          email: email.trim(),
          password,
          lastPeriodDate: lastPeriodDate || undefined,
          cycleLength,
        });
        if (res.error) {
          setError(res.error);
        } else if (res.requiresEmailConfirmation) {
          setInfoMsg(
            'Account created! Please check your email inbox to confirm your address, then sign in.',
          );
          setMode('login');
          setPassword('');
        }
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-12 items-stretch">
      {/* Editorial Brand Showcase (Desktop Left) */}
      <section className="hidden lg:flex lg:col-span-6 xl:col-span-7 flex-col justify-between p-12 xl:p-16 border-r border-[var(--pb-border)] relative overflow-hidden">
        <div className="flex items-center gap-3">
          <BrandMark size={44} />
          <div>
            <div className="font-editorial text-3xl leading-none">
              Period<span className="text-[var(--pb-rose)]">Bio</span>
            </div>
            <div className="text-[11px] uppercase tracking-[0.18em] text-[var(--pb-text-muted)] mt-1">
              Menstrual Biology &amp; Nutritional Wellness
            </div>
          </div>
        </div>

        <div className="max-w-lg space-y-6 my-auto">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[var(--pb-rose-soft)] border border-[var(--pb-border-hover)] text-xs text-[var(--pb-rose)]">
            <Sparkles size={13} /> Evidence-informed cycle intelligence
          </div>
          <h1 className="font-editorial text-5xl xl:text-6xl leading-[1.08] font-normal">
            Understand your rhythm, <em className="text-[var(--pb-rose)] italic">nourish</em> every
            phase.
          </h1>
          <p className="text-base text-[var(--pb-text-secondary)] leading-relaxed">
            Track cycle phases across variable cycle lengths, visualise symptom and energy patterns,
            explore Indian-diet-aware phase nutrition, and consult BioPulse AI with full cycle
            context.
          </p>

          <div className="grid grid-cols-2 gap-3.5 pt-2">
            <div className="pb-card-subtle p-4">
              <div className="flex items-center gap-2 text-xs font-medium text-[var(--pb-champagne)] mb-1">
                <Activity size={14} /> Adaptive Cycle Engine
              </div>
              <p className="text-xs text-[var(--pb-text-muted)] leading-relaxed">
                Supports 21–45 day cycles with ~14-day luteal estimates and transparent uncertainty
                windows.
              </p>
            </div>
            <div className="pb-card-subtle p-4">
              <div className="flex items-center gap-2 text-xs font-medium text-[var(--pb-teal)] mb-1">
                <ShieldCheck size={14} /> Private &amp; Isolated
              </div>
              <p className="text-xs text-[var(--pb-text-muted)] leading-relaxed">
                Strict per-user data isolation with backend-only AI requests and zero exposed keys.
              </p>
            </div>
          </div>
        </div>

        <p className="text-xs text-[var(--pb-text-muted)] max-w-md leading-relaxed">
          PeriodBio offers educational cycle estimates and general wellbeing support. It does not
          provide medical diagnosis, fertility monitoring, or contraception advice.
        </p>
      </section>

      {/* Auth Form Panel */}
      <section className="lg:col-span-6 xl:col-span-5 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md pb-card p-7 sm:p-9 pb-animate-in">
          <div className="lg:hidden flex flex-col items-center text-center mb-6">
            <BrandMark size={54} />
            <h1 className="font-editorial text-4xl mt-3">
              Period<span className="text-[var(--pb-rose)]">Bio</span>
            </h1>
            <p className="text-xs text-[var(--pb-text-muted)] mt-1">
              Science-informed cycle &amp; nutritional wellness
            </p>
          </div>

          <div
            role="tablist"
            aria-label="Authentication mode"
            className="flex rounded-full p-1 bg-[#0c0a18] border border-[var(--pb-border)] mb-6"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              onClick={() => switchMode('login')}
              className={`flex-1 py-2 text-xs font-medium rounded-full transition-colors cursor-pointer ${
                mode === 'login'
                  ? 'bg-[var(--pb-rose)] text-white shadow'
                  : 'text-[var(--pb-text-secondary)] hover:text-white'
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'register'}
              onClick={() => switchMode('register')}
              className={`flex-1 py-2 text-xs font-medium rounded-full transition-colors cursor-pointer ${
                mode === 'register'
                  ? 'bg-[var(--pb-rose)] text-white shadow'
                  : 'text-[var(--pb-text-secondary)] hover:text-white'
              }`}
            >
              Create account
            </button>
          </div>

          <div className="mb-5">
            <h2 className="font-editorial text-3xl">
              {mode === 'login' ? 'Welcome back' : 'Begin your cycle journal'}
            </h2>
            <p className="text-xs text-[var(--pb-text-muted)] mt-1">
              {authMode === 'supabase'
                ? 'Authenticated via Supabase Auth'
                : 'Connected to local PeriodBio development server'}
            </p>
          </div>

          {sessionNotice && !error && (
            <div
              role="status"
              className="mb-4 rounded-xl px-3.5 py-2.5 text-xs bg-[rgba(229,185,112,0.12)] border border-[rgba(229,185,112,0.38)] text-[var(--pb-champagne)]"
            >
              {sessionNotice}
            </div>
          )}

          {error && (
            <div className="mb-4 rounded-xl px-3.5 py-2.5 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
              {error}
            </div>
          )}

          {infoMsg && (
            <div className="mb-4 rounded-xl px-3.5 py-2.5 text-xs bg-[#6aaa5e]/15 border border-[#6aaa5e]/40 text-[#9ce092]">
              {infoMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {mode === 'register' && (
              <div>
                <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                  Your name
                </label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Priya"
                  className="pb-input"
                />
              </div>
            )}

            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="pb-input"
              />
            </div>

            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Password
              </label>
              <input
                type="password"
                required
                minLength={mode === 'register' ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === 'register' ? 'At least 8 characters' : '••••••••'}
                className="pb-input"
              />
            </div>

            {mode === 'register' && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                <div>
                  <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                    Last period start
                  </label>
                  <input
                    type="date"
                    max={todayIso}
                    value={lastPeriodDate}
                    onChange={(e) => setLastPeriodDate(e.target.value)}
                    className="pb-input"
                  />
                </div>
                <div>
                  <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                    Usual cycle length
                  </label>
                  <input
                    type="number"
                    min={21}
                    max={45}
                    value={cycleLength}
                    onChange={(e) => setCycleLength(Number(e.target.value) || 28)}
                    className="pb-input"
                  />
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="pb-btn-primary w-full mt-2 py-3"
            >
              {submitting
                ? 'Please wait...'
                : mode === 'login'
                  ? 'Sign in'
                  : 'Create account'}
              <ArrowRight size={15} />
            </button>
          </form>
        </div>
      </section>
    </div>
  );
}
