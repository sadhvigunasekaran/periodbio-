import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  Droplets,
  Flame,
  Info,
  Leaf,
  RefreshCw,
  Sparkles,
  Zap,
} from 'lucide-react';
import { CycleRing, HormoneCurveChart } from '../components/CycleVisuals';
import { FormattedText } from '../components/FormattedText';
import { useAuth } from '../context/AuthContext';
import { fetchDailyAiInsight } from '../lib/api';
import type { BioPulseReply, DailyInsights } from '../lib/types';

interface DashboardPageProps {
  insights: DailyInsights | null;
  loading: boolean;
  error: string | null;
  showDetailedDisclaimers?: boolean;
  onRefresh: () => void;
  onOpenLogPeriod: () => void;
}

function formatReadableDate(iso: string | null): string {
  if (!iso) return 'Not available';
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function greetingPrefix(): string {
  const hr = new Date().getHours();
  if (hr < 12) return 'Good morning';
  if (hr < 17) return 'Good afternoon';
  return 'Good evening';
}

export function DashboardPage({
  insights,
  loading,
  error,
  showDetailedDisclaimers = true,
  onRefresh,
  onOpenLogPeriod,
}: DashboardPageProps) {
  const { user } = useAuth();
  const [aiReply, setAiReply] = useState<BioPulseReply | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);

  async function handleGenerateInsight() {
    setAiLoading(true);
    setAiError(null);
    try {
      const res = await fetchDailyAiInsight();
      setAiReply(res);
    } catch (err) {
      setAiError(err instanceof Error ? err.message : 'Could not reach BioPulse.');
    } finally {
      setAiLoading(false);
    }
  }

  if ((loading || !insights) && !error) {
    return (
      <div className="space-y-4 pb-animate-in">
        <div className="h-44 rounded-3xl bg-white/[0.04] animate-pulse" />
        <div className="grid lg:grid-cols-3 gap-4">
          <div className="h-64 rounded-2xl bg-white/[0.04] animate-pulse" />
          <div className="h-64 rounded-2xl bg-white/[0.04] animate-pulse lg:col-span-2" />
        </div>
      </div>
    );
  }

  if (error || !insights) {
    return (
      <div className="pb-card p-8 text-center space-y-4">
        <p className="text-sm text-[#f59cb2]">{error || 'Unable to load cycle dashboard.'}</p>
        <button type="button" onClick={onRefresh} className="pb-btn-primary">
          <RefreshCw size={15} /> Retry
        </button>
      </div>
    );
  }

  const { cycle, physiology } = insights;

  const regularityMeta = {
    regular: { label: 'Regular Pattern', cls: 'text-[#82d69a] bg-[#82d69a]/12 border-[#82d69a]/30' },
    irregular: {
      label: 'Irregular / Variable',
      cls: 'text-[#f2be7e] bg-[#f2be7e]/12 border-[#f2be7e]/30',
    },
    insufficient_data: {
      label: 'Building History',
      cls: 'text-[var(--pb-mauve)] bg-[var(--pb-mauve)]/12 border-[var(--pb-mauve)]/30',
    },
  }[cycle.history.regularity_status];

  return (
    <div className="space-y-6 pb-animate-in">
      {/* Greeting Row */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-[var(--pb-text-muted)]">
            {greetingPrefix()}, {user?.fullName || 'Member'}
          </p>
          <h1 className="font-editorial text-3xl sm:text-4xl mt-0.5">Your Cycle Overview</h1>
        </div>
        <div className="flex items-center gap-2.5">
          <span className={`text-xs px-3 py-1 rounded-full border ${regularityMeta.cls}`}>
            {regularityMeta.label}
          </span>
          <button type="button" onClick={onOpenLogPeriod} className="pb-btn-primary text-xs py-2">
            <Droplets size={14} /> Log Period
          </button>
        </div>
      </div>

      {/* Hero Phase Banner */}
      <section className={`pb-card pb-phase-${cycle.phase_key} p-6 sm:p-7 relative overflow-hidden`}>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-5">
          <div className="space-y-2.5">
            <div className="text-[11px] uppercase tracking-[0.16em] text-white/65">
              {cycle.has_period_data ? 'Current Estimated Phase' : 'Cycle Setup Needed'}
            </div>
            <h2 className="font-editorial text-4xl sm:text-5xl leading-none text-white">
              {cycle.has_period_data ? `${cycle.phase_name} Phase` : 'Log Your Last Period'}
            </h2>
            <p className="text-sm text-white/75">
              {cycle.has_period_data
                ? `Estimated Day ${cycle.cycle_day} of a ~${cycle.effective_cycle_length}-day cycle`
                : 'Add your most recent period start date to unlock personalised phase estimates.'}
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              {cycle.hormones.map((h) => (
                <span
                  key={h}
                  className="text-xs px-3 py-1 rounded-full bg-white/10 border border-white/15 text-white/90"
                >
                  {h}
                </span>
              ))}
            </div>
          </div>

          <div className="flex sm:flex-row md:flex-col items-start md:items-end justify-between gap-2 shrink-0 bg-black/20 rounded-2xl p-4 border border-white/10 min-w-[200px]">
            <div className="text-[10px] uppercase tracking-wider text-white/60">
              Estimated Next Period
            </div>
            <div className="font-editorial text-4xl leading-none text-white">
              {cycle.days_until_next_period !== null
                ? `${cycle.days_until_next_period} days`
                : '—'}
            </div>
            <div className="text-xs text-white/75">
              {cycle.estimated_next_period
                ? `${formatReadableDate(cycle.estimated_next_period)} (±${cycle.history.prediction_window_plus_minus_days}d)`
                : 'Log a period to estimate'}
            </div>
          </div>
        </div>
      </section>

      {/* Uncertainty / Irregularity / Forward-Projection Notice */}
      {(showDetailedDisclaimers ||
        cycle.history.regularity_status === 'irregular' ||
        cycle.is_projected_forward) && (
        <div
          className={`rounded-2xl px-4 py-3 text-xs leading-relaxed flex items-start gap-3 border ${
            cycle.history.regularity_status === 'irregular' || cycle.is_projected_forward
              ? 'bg-[#e8b878]/10 border-[#e8b878]/30 text-[#f5d8a8]'
              : 'bg-white/[0.03] border-[var(--pb-border)] text-[var(--pb-text-secondary)]'
          }`}
        >
          {cycle.history.regularity_status === 'irregular' || cycle.is_projected_forward ? (
            <AlertTriangle size={16} className="shrink-0 mt-0.5 text-[var(--pb-champagne)]" />
          ) : (
            <Info size={16} className="shrink-0 mt-0.5 text-[var(--pb-mauve)]" />
          )}
          <span>{cycle.history.uncertainty_message}</span>
        </div>
      )}

      {/* Core Visual Row: Cycle Ring + Hormone Curve */}
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="pb-card p-6 lg:col-span-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="font-editorial text-2xl">Cycle Rhythm</h3>
              <p className="text-xs text-[var(--pb-text-muted)]">
                Adaptive {cycle.effective_cycle_length}-day phase model (~14d luteal anchor)
              </p>
            </div>
            <Link
              to="/calendar"
              className="text-xs text-[var(--pb-rose)] hover:underline inline-flex items-center gap-1"
            >
              Calendar <ArrowRight size={13} />
            </Link>
          </div>
          <CycleRing cycle={cycle} />
        </div>

        <div className="pb-card p-6 lg:col-span-7 flex flex-col justify-between space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="font-editorial text-2xl">Hormonal Pattern Reference</h3>
              {showDetailedDisclaimers && (
                <p className="text-xs text-[var(--pb-text-muted)]">
                  Illustrative relative curve — not a personal hormone lab measurement
                </p>
              )}
            </div>
            <div className="flex items-center gap-3 text-[11px] text-[var(--pb-text-secondary)]">
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#d96280]" /> Oestrogen
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#b485d8]" /> Progesterone
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#e8b878]" /> LH
              </span>
            </div>
          </div>

          <HormoneCurveChart cycle={cycle} />

          <div className="grid grid-cols-3 gap-3 pt-2 border-t border-[var(--pb-border)]">
            <div className="pb-card-subtle p-3">
              <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)]">
                Last Logged
              </div>
              <div className="text-sm font-medium mt-0.5">
                {formatReadableDate(cycle.last_period_date)}
              </div>
            </div>
            <div className="pb-card-subtle p-3">
              <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)]">
                Est. Ovulation
              </div>
              <div className="text-sm font-medium mt-0.5 text-[var(--pb-champagne)]">
                {formatReadableDate(cycle.estimated_ovulation_date)}
              </div>
            </div>
            <div className="pb-card-subtle p-3">
              <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)]">
                Avg Observed
              </div>
              <div className="text-sm font-medium mt-0.5">
                {cycle.history.average_cycle_length
                  ? `${cycle.history.average_cycle_length} days`
                  : `${cycle.effective_cycle_length}d (default)`}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* BioPulse AI Daily Insight Card */}
      <section className="pb-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1 rounded-full bg-[var(--pb-rose-soft)] border border-[var(--pb-border-hover)] text-[var(--pb-rose)]">
              <Sparkles size={13} /> BioPulse Daily Insight
            </span>
            <span className="text-xs text-[var(--pb-text-muted)]">
              Contextualised to Day {cycle.cycle_day} ({cycle.phase_name})
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void handleGenerateInsight()}
              disabled={aiLoading}
              className="pb-btn-primary text-xs py-2"
            >
              <Sparkles size={13} />
              {aiLoading ? 'Generating...' : aiReply ? 'Refresh Insight' : "Generate Today's Insight"}
            </button>
            <Link to="/biopulse" className="pb-btn-secondary text-xs py-2">
              Open Chat <ArrowRight size={13} />
            </Link>
          </div>
        </div>

        {aiLoading && (
          <div className="flex items-center gap-2 py-3">
            <div className="pb-dot" />
            <div className="pb-dot" />
            <div className="pb-dot" />
            <span className="text-xs text-[var(--pb-text-muted)] ml-2">
              BioPulse is preparing your personalised phase insight...
            </span>
          </div>
        )}

        {aiError && <p className="text-xs text-[#f59cb2]">{aiError}</p>}

        {!aiLoading && aiReply && (
          <div className="rounded-xl p-4 bg-white/[0.03] border border-[var(--pb-border)] text-sm text-[var(--pb-text)]">
            <FormattedText text={aiReply.reply} />
            <div className="mt-3 pt-2.5 border-t border-[var(--pb-border)] flex flex-wrap justify-between gap-2 text-[11px] text-[var(--pb-text-muted)]">
              <span>Model: {aiReply.model_used}</span>
              <span>{aiReply.fallback_used ? 'Offline fallback active' : 'General wellness information only'}</span>
            </div>
          </div>
        )}

        {!aiLoading && !aiReply && !aiError && (
          <p className="text-xs text-[var(--pb-text-secondary)]">
            Click <strong>Generate Today&apos;s Insight</strong> for a concise, Indian-diet-friendly
            summary tailored to your estimated phase and recent symptom logs.
          </p>
        )}
      </section>

      {/* Physiology & Nutrition Grid */}
      <div className="grid lg:grid-cols-2 gap-5">
        {/* Metabolic Speedometer */}
        <section className="pb-card p-6 space-y-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-[var(--pb-mauve)]">
                <Flame size={14} /> Metabolic Speedometer
              </div>
              <h3 className="font-editorial text-2xl mt-0.5">Illustrative Energy &amp; Macros</h3>
            </div>
            {showDetailedDisclaimers && (
              <span className="text-[10px] px-2.5 py-1 rounded-full bg-white/[0.04] border border-[var(--pb-border)] text-[var(--pb-text-muted)]">
                Educational Estimate
              </span>
            )}
          </div>

          <div className="grid grid-cols-3 gap-2.5">
            <div className="pb-card-subtle p-3 text-center">
              <div className="text-xl font-semibold text-[var(--pb-champagne)]">
                {physiology.base_bmr_kcal.toLocaleString()}
              </div>
              <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)] mt-0.5">
                Base Ref kcal
              </div>
            </div>
            <div className="pb-card-subtle p-3 text-center">
              <div className="text-xl font-semibold text-[var(--pb-rose)]">
                {physiology.bmr_shift_kcal > 0 ? `+${physiology.bmr_shift_kcal}` : '0'}
              </div>
              <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)] mt-0.5">
                Phase Shift
              </div>
            </div>
            <div className="pb-card-subtle p-3 text-center">
              <div className="text-xl font-semibold text-[var(--pb-teal)]">
                {physiology.estimated_total_kcal.toLocaleString()}
              </div>
              <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)] mt-0.5">
                Est. Total
              </div>
            </div>
          </div>

          <div className="space-y-2.5">
            {physiology.macros.map((m, i) => {
              const colors = ['var(--pb-champagne)', 'var(--pb-rose)', 'var(--pb-mauve)'];
              return (
                <div key={m.name} className="flex items-center gap-3 text-xs">
                  <span className="w-16 text-[var(--pb-text-secondary)]">{m.name}</span>
                  <div className="flex-1 h-2 rounded-full bg-white/[0.06] overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-500"
                      style={{ width: `${m.percent}%`, backgroundColor: colors[i % colors.length] }}
                    />
                  </div>
                  <span className="w-16 text-right text-[var(--pb-text)] font-medium">
                    {m.grams}g ({m.percent}%)
                  </span>
                </div>
              );
            })}
          </div>

          <p className="text-xs text-[var(--pb-text-muted)] leading-relaxed">
            {physiology.bmr_explanation}
            {showDetailedDisclaimers && (
              <>
                {' '}
                <span className="opacity-80">({physiology.bmr_source_label})</span>
              </>
            )}
          </p>
        </section>

        {/* Micronutrient Tanks */}
        <section className="pb-card p-6 space-y-4">
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-[var(--pb-champagne)]">
                <Zap size={14} /> Micronutrient Focus
              </div>
              <h3 className="font-editorial text-2xl mt-0.5">Phase Nutrient Priorities</h3>
            </div>
            {showDetailedDisclaimers && (
              <span className="text-[10px] px-2.5 py-1 rounded-full bg-white/[0.04] border border-[var(--pb-border)] text-[var(--pb-text-muted)]">
                Illustrative Index
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {physiology.nutrients.map((n) => (
              <div key={n.name} className="pb-card-subtle p-3.5 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-[var(--pb-text)]">{n.name}</span>
                  <span className="font-semibold" style={{ color: n.color }}>
                    {n.level_pct}%
                  </span>
                </div>
                <div className="h-2 rounded-full bg-white/[0.07] overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{ width: `${n.level_pct}%`, backgroundColor: n.color }}
                  />
                </div>
                <div className="text-[11px] text-[var(--pb-text-muted)]">{n.status_label}</div>
                <div className="text-[11px] text-[var(--pb-teal)]">Sources: {n.food_sources}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Insulin Sensitivity Guide */}
        <section className="pb-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-[var(--pb-teal)]">
                <CalendarClock size={14} /> Insulin Sensitivity Context
              </div>
              <h3 className="font-editorial text-2xl mt-0.5">Glycemic Guidance</h3>
            </div>
            {showDetailedDisclaimers && (
              <span className="text-[10px] px-2.5 py-1 rounded-full bg-white/[0.04] border border-[var(--pb-border)] text-[var(--pb-text-muted)]">
                Illustrative
              </span>
            )}
          </div>

          <div className="flex items-center gap-3">
            <span className="text-[11px] text-[#6aaa5e] w-14">Higher</span>
            <div className="flex-1 h-2.5 rounded-full relative bg-gradient-to-r from-[#58b578] via-[#d4a843] to-[#e05b73]">
              <div
                className="w-4 h-4 rounded-full bg-white border-2 border-[#0a0c18] shadow-md absolute top-1/2 -translate-y-1/2 -translate-x-1/2 transition-all duration-500"
                style={{ left: `${physiology.insulin_meter_pos}%` }}
              />
            </div>
            <span className="text-[11px] text-[#e05b73] w-16 text-right">Lower</span>
          </div>

          <p className="text-xs text-[var(--pb-text-secondary)] leading-relaxed">
            {physiology.insulin_description}
          </p>

          <div className="flex flex-wrap gap-2">
            {physiology.glycemic_foods.map((g) => (
              <span
                key={g.name}
                className={`text-xs px-3 py-1 rounded-full border ${
                  g.glycemic_tier === 'low'
                    ? 'border-[#6aaa5e]/40 bg-[#6aaa5e]/10 text-[#8ad48a]'
                    : 'border-[#e8b878]/40 bg-[#e8b878]/10 text-[var(--pb-champagne)]'
                }`}
              >
                {g.name} · {g.glycemic_tier === 'low' ? 'Lower GI' : 'Higher GI'}
              </span>
            ))}
          </div>
        </section>

        {/* Liver-Endocrine Filter */}
        <section className="pb-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-[#7ddc9a]">
                <Leaf size={14} /> Hepatic Oestrogen Clearance
              </div>
              <h3 className="font-editorial text-2xl mt-0.5">Liver-Endocrine Context</h3>
            </div>
            <span className="text-sm font-semibold text-[#7ddc9a]">
              {physiology.hepatic_clearance_pct}%
            </span>
          </div>

          <div className="h-2.5 rounded-full bg-white/[0.06] overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-[#4bc98a] to-[#a7e05a] transition-all duration-500"
              style={{ width: `${physiology.hepatic_clearance_pct}%` }}
            />
          </div>

          <p className="text-xs text-[var(--pb-text-secondary)] leading-relaxed">
            {physiology.hepatic_clearance_description}
          </p>

          <div className="flex flex-wrap gap-2">
            {physiology.hepatic_support_foods.map((food) => (
              <span
                key={food}
                className="text-xs px-3 py-1 rounded-full bg-[#7ddc9a]/10 border border-[#7ddc9a]/30 text-[#97e8b1]"
              >
                {food}
              </span>
            ))}
          </div>
        </section>
      </div>

      {/* Eat Today — Indian-Diet Phase Food Deck */}
      <section className="pb-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-editorial text-2xl">Eat Today — {physiology.name} Phase</h3>
            <p className="text-xs text-[var(--pb-text-muted)]">
              Indian-kitchen-friendly food suggestions for your current phase
            </p>
          </div>
          <Link
            to="/nutrition"
            className="text-xs text-[var(--pb-rose)] hover:underline inline-flex items-center gap-1"
          >
            Full Nutrition Guide <ArrowRight size={13} />
          </Link>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3">
          {physiology.foods.map((f) => (
            <div
              key={f.name}
              className="pb-card-subtle p-4 text-center flex flex-col items-center gap-1.5 hover:border-[var(--pb-border-hover)] transition-colors"
            >
              <span className="text-3xl mb-0.5" aria-hidden="true">
                {f.emoji}
              </span>
              <div className="text-xs font-medium text-[var(--pb-text)]">{f.name}</div>
              <div className="text-[11px] text-[var(--pb-text-muted)] leading-snug">{f.reason}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Transparent Educational & Medical Safety Disclaimer (core safety notice always remains visible) */}
      <p className="text-[11px] text-[var(--pb-text-muted)] leading-relaxed px-1">
        {showDetailedDisclaimers ? `${insights.educational_disclaimer} ` : ''}
        {insights.medical_disclaimer}
      </p>
    </div>
  );
}
