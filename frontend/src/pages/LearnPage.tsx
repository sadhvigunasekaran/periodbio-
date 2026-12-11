import { useEffect, useState } from 'react';
import { BookOpen, FlaskConical, Lightbulb, ShieldAlert } from 'lucide-react';
import { fetchLearnLibrary } from '../lib/api';
import type { LearnPhase } from '../lib/types';

export function LearnPage() {
  const [phases, setPhases] = useState<LearnPhase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLearnLibrary()
      .then(setPhases)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load Learn library.'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6 pb-animate-in">
      <div>
        <p className="text-xs uppercase tracking-[0.16em] text-[var(--pb-text-muted)]">
          Menstrual Physiology &amp; Evidence Transparency
        </p>
        <h1 className="font-editorial text-3xl sm:text-4xl mt-0.5">The Biology Behind Your Cycle</h1>
      </div>

      {error && (
        <div className="rounded-xl px-4 py-3 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-52 rounded-2xl bg-white/[0.04] animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid md:grid-cols-2 gap-5">
          {phases.map((p) => (
            <article
              key={p.key}
              className="pb-card p-6 space-y-4 flex flex-col justify-between"
              style={{ borderLeftWidth: '4px', borderLeftColor: p.color }}
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-editorial text-3xl" style={{ color: p.color }}>
                    {p.name} Phase
                  </h2>
                  <span className="text-[11px] px-2.5 py-1 rounded-full bg-white/[0.05] text-[var(--pb-text-muted)]">
                    {p.default_day_range}
                  </span>
                </div>

                <div className="space-y-1.5">
                  <div className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)]">
                    <FlaskConical size={12} /> Established Cycle Physiology
                  </div>
                  <p className="text-sm text-[var(--pb-text-secondary)] leading-relaxed">
                    {p.biology}
                  </p>
                </div>
              </div>

              <div className="rounded-xl p-3.5 bg-white/[0.03] border border-[var(--pb-border)] text-xs text-[var(--pb-text)] leading-relaxed flex items-start gap-2.5">
                <Lightbulb size={15} className="shrink-0 mt-0.5 text-[var(--pb-champagne)]" />
                <div>
                  <span className="text-[10px] uppercase tracking-wider text-[var(--pb-champagne)] block mb-0.5">
                    General Wellness Guidance
                  </span>
                  {p.practical_tip}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Scientific Integrity & Epistemic Boundaries Card */}
      <section className="pb-card p-6 space-y-4">
        <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-[var(--pb-mauve)] font-medium">
          <BookOpen size={14} /> Understanding Estimates vs. Clinical Measurements
        </div>
        <div className="grid md:grid-cols-3 gap-4 text-xs text-[var(--pb-text-secondary)] leading-relaxed">
          <div className="pb-card-subtle p-4 space-y-1.5">
            <h3 className="text-sm font-medium text-[var(--pb-text)]">1. Calendar Estimates</h3>
            <p>
              PeriodBio anchors estimated ovulation roughly 14 days before the expected next period
              across 21–45 day cycles. Real ovulation timing varies across individuals and cycles,
              especially when cycles are irregular.
            </p>
          </div>
          <div className="pb-card-subtle p-4 space-y-1.5">
            <h3 className="text-sm font-medium text-[var(--pb-text)]">
              2. Educational Indicators
            </h3>
            <p>
              Phase metabolic shifts, micronutrient gauges, glycemic markers, and liver-endocrine
              bars illustrate general physiological patterns — they are not blood tests, continuous
              glucose readings, or personal prescriptions.
            </p>
          </div>
          <div className="pb-card-subtle p-4 space-y-1.5">
            <h3 className="text-sm font-medium text-[var(--pb-text)] flex items-center gap-1.5">
              <ShieldAlert size={14} className="text-[var(--pb-rose)]" /> When to Seek Care
            </h3>
            <p>
              Consult a qualified healthcare professional for severe pelvic pain, very heavy
              bleeding, cycles persistently shorter than 21 or longer than 38 days, missed periods,
              or sudden changes in symptoms.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
