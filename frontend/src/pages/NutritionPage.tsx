import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Flame, Leaf, Settings2, Utensils } from 'lucide-react';
import { fetchAllNutrition, fetchProfile } from '../lib/api';
import type { CycleStatus, PhaseKey, PhasePhysiology, UserProfile } from '../lib/types';

export function NutritionPage({
  cycleStatus,
  showDetailedDisclaimers = true,
}: {
  cycleStatus: CycleStatus | null;
  showDetailedDisclaimers?: boolean;
}) {
  const [phases, setPhases] = useState<PhasePhysiology[]>([]);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [selectedKey, setSelectedKey] = useState<PhaseKey>(cycleStatus?.phase_key ?? 'menstrual');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cycleStatus?.phase_key) {
      setSelectedKey(cycleStatus.phase_key);
    }
  }, [cycleStatus?.phase_key]);

  useEffect(() => {
    Promise.all([fetchAllNutrition(), fetchProfile()])
      .then(([n, p]) => {
        setPhases(n);
        setProfile(p);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load nutrition data.'))
      .finally(() => setLoading(false));
  }, []);

  const active = phases.find((p) => p.key === selectedKey) ?? phases[0];
  const showMethodologyNotes =
    profile?.preferences.show_scientific_disclaimers ?? showDetailedDisclaimers;

  return (
    <div className="space-y-6 pb-animate-in">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-[var(--pb-text-muted)]">
            Phase-Specific Indian &amp; Balanced Dietary Guide
          </p>
          <h1 className="font-editorial text-3xl sm:text-4xl mt-0.5">Personalised Nutrition</h1>
        </div>
        <Link to="/profile" className="pb-btn-secondary text-xs py-2">
          <Settings2 size={14} /> Diet:{' '}
          <span className="capitalize">
            {(profile?.preferences.dietary_preference ?? 'indian_balanced').replace('_', ' ')}
          </span>
        </Link>
      </div>

      {error && (
        <div className="rounded-xl px-4 py-3 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
          {error}
        </div>
      )}

      {/* Phase Tabs */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        {phases.map((p) => {
          const isSelected = p.key === selectedKey;
          const isCurrent = cycleStatus?.has_period_data && cycleStatus.phase_key === p.key;
          return (
            <button
              key={p.key}
              type="button"
              onClick={() => setSelectedKey(p.key)}
              className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
                isSelected
                  ? 'bg-[var(--pb-surface-2)] border-[var(--pb-rose)] shadow-lg'
                  : 'bg-white/[0.025] border-[var(--pb-border)] hover:border-white/25'
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: p.color }} />
                {isCurrent && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-[var(--pb-rose-soft)] text-[var(--pb-rose)] font-medium">
                    Current
                  </span>
                )}
              </div>
              <div className="font-editorial text-xl mt-2">{p.name}</div>
              <div className="text-[11px] text-[var(--pb-text-muted)]">
                {p.bmr_shift_kcal > 0 ? `+${p.bmr_shift_kcal} kcal ref` : 'Baseline ref'}
              </div>
            </button>
          );
        })}
      </div>

      {loading || !active ? (
        <div className="h-72 rounded-2xl bg-white/[0.04] animate-pulse" />
      ) : (
        <div className="space-y-5">
          {/* Featured Phase Foods */}
          <section className="pb-card p-6 space-y-4">
            <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-[var(--pb-champagne)] font-medium">
              <Utensils size={14} /> Key Foods for {active.name} Phase
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
              {active.foods.map((food) => (
                <div key={food.name} className="pb-card-subtle p-4 text-center space-y-1.5">
                  <div className="text-3xl">{food.emoji}</div>
                  <div className="text-sm font-medium">{food.name}</div>
                  <p className="text-xs text-[var(--pb-text-muted)]">{food.reason}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Energy, Glycemic & Hepatic Details */}
          <div className="grid lg:grid-cols-2 gap-5">
            <section className="pb-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-[var(--pb-mauve)] font-medium">
                  <Flame size={14} /> Energy &amp; Macro Reference
                </div>
                <span className="text-sm font-semibold text-[var(--pb-teal)]">
                  ~{active.estimated_total_kcal.toLocaleString()} kcal
                </span>
              </div>
              <p className="text-xs text-[var(--pb-text-secondary)] leading-relaxed">
                {active.bmr_explanation}
              </p>
              <div className="space-y-2.5">
                {active.macros.map((m, idx) => {
                  const colors = ['var(--pb-champagne)', 'var(--pb-rose)', 'var(--pb-mauve)'];
                  return (
                    <div key={m.name} className="flex items-center gap-3 text-xs">
                      <span className="w-16 text-[var(--pb-text-secondary)]">{m.name}</span>
                      <div className="flex-1 h-2.5 rounded-full bg-white/[0.06] overflow-hidden">
                        <div
                          className="h-full rounded-full"
                          style={{ width: `${m.percent}%`, backgroundColor: colors[idx % colors.length] }}
                        />
                      </div>
                      <span className="w-20 text-right font-medium">
                        {m.grams}g ({m.percent}%)
                      </span>
                    </div>
                  );
                })}
              </div>

              <div className="pt-3 border-t border-[var(--pb-border)] space-y-2">
                <div className="text-xs font-medium text-[var(--pb-text)]">
                  Micronutrient Priorities
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  {active.nutrients.map((n) => (
                    <div key={n.name} className="pb-card-subtle p-3">
                      <div className="flex justify-between text-xs font-medium">
                        <span>{n.name}</span>
                        <span style={{ color: n.color }}>{n.level_pct}%</span>
                      </div>
                      <div className="text-[11px] text-[var(--pb-teal)] mt-1">{n.food_sources}</div>
                    </div>
                  ))}
                </div>
              </div>
            </section>

            <section className="pb-card p-6 space-y-5">
              <div className="space-y-2.5">
                <h3 className="font-editorial text-2xl">Glycemic Balance Examples</h3>
                <p className="text-xs text-[var(--pb-text-secondary)] leading-relaxed">
                  {active.insulin_description}
                </p>
                <div className="grid grid-cols-2 gap-2.5 pt-1">
                  {active.glycemic_foods.map((g) => (
                    <div
                      key={g.name}
                      className={`p-3 rounded-xl border text-xs flex items-center justify-between ${
                        g.glycemic_tier === 'low'
                          ? 'border-[#6aaa5e]/35 bg-[#6aaa5e]/8 text-[#96db96]'
                          : 'border-[#e8b878]/35 bg-[#e8b878]/8 text-[var(--pb-champagne)]'
                      }`}
                    >
                      <span>{g.name}</span>
                      <span className="text-[10px] uppercase">
                        {g.glycemic_tier === 'low' ? 'Lower GI' : 'Higher GI'}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="pt-4 border-t border-[var(--pb-border)] space-y-2.5">
                <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-[#7ddc9a] font-medium">
                  <Leaf size={14} /> Hepatic &amp; Fibre-Rich Choices
                </div>
                <p className="text-xs text-[var(--pb-text-secondary)] leading-relaxed">
                  {active.hepatic_clearance_description}
                </p>
                <div className="flex flex-wrap gap-2">
                  {active.hepatic_support_foods.map((f) => (
                    <span
                      key={f}
                      className="text-xs px-3 py-1 rounded-full bg-[#7ddc9a]/10 border border-[#7ddc9a]/30 text-[#97e8b1]"
                    >
                      {f}
                    </span>
                  ))}
                </div>
              </div>
            </section>
          </div>

          <p className="text-[11px] text-[var(--pb-text-muted)] leading-relaxed">
            {showMethodologyNotes
              ? `Nutrition targets and phase gauges are illustrative general wellness references (base reference: ${active.bmr_source_label}). `
              : ''}
            Consult a registered dietitian or physician for individualised clinical nutrition plans.
          </p>
        </div>
      )}
    </div>
  );
}
