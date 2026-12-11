import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Check, Sparkles, Trash2, TrendingUp } from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { FormattedText } from '../components/FormattedText';
import {
  deleteSymptomLog,
  fetchSymptomAiAdvice,
  fetchSymptomAnalytics,
  fetchSymptomCatalog,
  fetchSymptomLogs,
  saveSymptomLog,
} from '../lib/api';
import { getLocalTodayIso } from '../lib/date';
import type {
  BioPulseReply,
  SymptomAnalytics,
  SymptomLog,
  SymptomOption,
} from '../lib/types';

const MOOD_EMOJIS = ['😔', '😕', '😐', '🙂', '😊', '😄', '🤩'];

export function SymptomsPage() {
  const todayIso = getLocalTodayIso();

  const [catalog, setCatalog] = useState<SymptomOption[]>([]);
  const [logs, setLogs] = useState<SymptomLog[]>([]);
  const [analytics, setAnalytics] = useState<SymptomAnalytics | null>(null);

  const [logDate, setLogDate] = useState(todayIso);
  const [selectedSymptoms, setSelectedSymptoms] = useState<string[]>([]);
  const [mood, setMood] = useState(6);
  const [energy, setEnergy] = useState(6);
  const [notes, setNotes] = useState('');

  const [saving, setSaving] = useState(false);
  const [savedBanner, setSavedBanner] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [advice, setAdvice] = useState<BioPulseReply | null>(null);
  const [adviceLoading, setAdviceLoading] = useState(false);

  const loadAll = useCallback(async () => {
    try {
      const [cat, history, stats] = await Promise.all([
        fetchSymptomCatalog(),
        fetchSymptomLogs(45),
        fetchSymptomAnalytics(90),
      ]);
      setCatalog(cat);
      setLogs(history);
      setAnalytics(stats);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load symptom journal.');
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  // Populate editor when choosing a date that has an entry, or reset cleanly for unlogged dates
  useEffect(() => {
    const match = logs.find((l) => l.log_date === logDate);
    if (match) {
      setSelectedSymptoms(match.symptoms);
      setMood(match.mood);
      setEnergy(match.energy);
      setNotes(match.notes ?? '');
    } else {
      setSelectedSymptoms([]);
      setMood(6);
      setEnergy(6);
      setNotes('');
    }
  }, [logDate, logs]);

  function toggleSymptom(name: string) {
    setSelectedSymptoms((prev) =>
      prev.includes(name) ? prev.filter((item) => item !== name) : [...prev, name],
    );
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSavedBanner(null);
    setSaving(true);
    try {
      await saveSymptomLog({
        log_date: logDate,
        symptoms: selectedSymptoms,
        mood,
        energy,
        notes: notes.trim() || null,
      });
      setSavedBanner(`Saved journal entry for ${logDate}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save entry.');
    } finally {
      setSaving(false);
    }
  }

  async function handleGetAdvice() {
    if (selectedSymptoms.length === 0) {
      setError('Select at least one symptom to request BioPulse symptom advice.');
      return;
    }
    setError(null);
    setAdviceLoading(true);
    try {
      const res = await fetchSymptomAiAdvice({ symptoms: selectedSymptoms, mood, energy });
      setAdvice(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load BioPulse advice.');
    } finally {
      setAdviceLoading(false);
    }
  }

  async function handleDelete(dateStr: string) {
    try {
      await deleteSymptomLog(dateStr);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete symptom entry.');
    }
  }

  return (
    <div className="space-y-6 pb-animate-in">
      <div>
        <p className="text-xs uppercase tracking-[0.16em] text-[var(--pb-text-muted)]">
          Daily Check-in &amp; Pattern Analysis
        </p>
        <h1 className="font-editorial text-3xl sm:text-4xl mt-0.5">Symptom &amp; Mood Journal</h1>
      </div>

      {error && (
        <div className="rounded-xl px-4 py-3 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
          {error}
        </div>
      )}

      {savedBanner && (
        <div className="rounded-xl px-4 py-3 text-xs bg-[#6aaa5e]/15 border border-[#6aaa5e]/40 text-[#9ce092] flex items-center gap-2">
          <Check size={14} /> {savedBanner}
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-5">
        {/* Left: Interactive Logger */}
        <form onSubmit={handleSave} className="pb-card p-6 lg:col-span-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-editorial text-2xl">Log How You Feel</h2>
              <p className="text-xs text-[var(--pb-text-muted)]">
                Log symptoms, mood, energy, or mood-only check-ins for any date
              </p>
            </div>
            <input
              type="date"
              max={todayIso}
              value={logDate}
              onChange={(e) => setLogDate(e.target.value)}
              className="pb-input max-w-[165px] py-2 text-xs"
            />
          </div>

          {/* 10 Tactile Symptom Chips */}
          <div>
            <div className="text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-2.5">
              Symptoms (optional)
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-2 gap-2.5">
              {catalog.map((s) => {
                const active = selectedSymptoms.includes(s.name);
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => toggleSymptom(s.name)}
                    className={`flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl border text-left text-xs transition-all cursor-pointer ${
                      active
                        ? 'bg-[var(--pb-rose-soft)] border-[var(--pb-rose)] text-white font-medium'
                        : 'bg-white/[0.025] border-[var(--pb-border)] text-[var(--pb-text-secondary)] hover:border-white/25'
                    }`}
                  >
                    <span className="text-lg">{s.emoji}</span>
                    <span>{s.name}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Mood Slider */}
          <div className="pb-card-subtle p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="uppercase tracking-wider text-[var(--pb-mauve)] font-medium">
                Mood
              </span>
              <span className="font-semibold text-[var(--pb-text)]">{mood} / 10</span>
            </div>
            <div className="flex justify-between text-base px-0.5" aria-hidden="true">
              {MOOD_EMOJIS.map((em) => (
                <span key={em}>{em}</span>
              ))}
            </div>
            <input
              type="range"
              min={1}
              max={10}
              value={mood}
              onChange={(e) => setMood(Number(e.target.value))}
              className="pb-range"
              aria-label="Mood rating from 1 to 10"
            />

            {/* 10-Dot Energy Picker (preserved from Project A) */}
            <div className="pt-2 border-t border-[var(--pb-border)] flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs uppercase tracking-wider text-[var(--pb-champagne)] font-medium">
                Energy ({energy}/10)
              </span>
              <div className="flex items-center gap-1.5">
                {Array.from({ length: 10 }, (_, idx) => {
                  const val = idx + 1;
                  const active = val <= energy;
                  return (
                    <button
                      key={val}
                      type="button"
                      aria-label={`Set energy to ${val}`}
                      onClick={() => setEnergy(val)}
                      className={`w-4 h-4 rounded-full border transition-all cursor-pointer ${
                        active
                          ? 'bg-[var(--pb-champagne)] border-[var(--pb-champagne)] scale-105'
                          : 'bg-white/[0.05] border-[var(--pb-border)] hover:border-white/35'
                      }`}
                    />
                  );
                })}
              </div>
            </div>
          </div>

          {/* Notes */}
          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
              Personal notes (optional)
            </label>
            <textarea
              rows={2}
              maxLength={500}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Sleep quality, meals, triggers, or what helped..."
              className="pb-input resize-none"
            />
          </div>

          <div className="flex flex-col sm:flex-row gap-2.5">
            <button type="submit" disabled={saving} className="pb-btn-primary flex-1">
              {saving ? 'Saving...' : 'Save Journal Entry'}
            </button>
            <button
              type="button"
              disabled={adviceLoading}
              onClick={() => void handleGetAdvice()}
              className="pb-btn-secondary flex-1"
            >
              <Sparkles size={14} className="text-[var(--pb-rose)]" />
              {adviceLoading ? 'Asking BioPulse...' : 'Get BioPulse Advice'}
            </button>
          </div>

          {advice && (
            <div className="rounded-xl p-4 bg-white/[0.03] border border-[var(--pb-border-hover)] text-sm space-y-2 pb-animate-in">
              <div className="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-[var(--pb-rose)] font-medium">
                <Sparkles size={12} /> BioPulse Symptom Context
              </div>
              <FormattedText text={advice.reply} />
              <p className="text-[10px] text-[var(--pb-text-muted)] pt-1">{advice.disclaimer}</p>
            </div>
          )}
        </form>

        {/* Right: Analytics & Patterns */}
        <div className="lg:col-span-6 space-y-5">
          <section className="pb-card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <div className="flex items-center gap-1.5 text-xs uppercase tracking-wider text-[var(--pb-teal)] font-medium">
                  <TrendingUp size={14} /> Mood &amp; Energy Trend
                </div>
                <h3 className="font-editorial text-2xl mt-0.5">Recent Check-ins</h3>
              </div>
              <span className="text-xs text-[var(--pb-text-muted)]">
                {analytics?.total_logs ?? 0} total logs
              </span>
            </div>

            {analytics && analytics.recent_trend.length > 0 ? (
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={analytics.recent_trend}
                    margin={{ top: 8, right: 10, left: -24, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                    <XAxis
                      dataKey="date"
                      stroke="#86729c"
                      fontSize={10}
                      tickFormatter={(v: string) => v.slice(5)}
                    />
                    <YAxis domain={[1, 10]} stroke="#86729c" fontSize={10} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#151126',
                        border: '1px solid rgba(204,170,232,0.2)',
                        borderRadius: '12px',
                        fontSize: '12px',
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="mood"
                      name="Mood"
                      stroke="#b485d8"
                      strokeWidth={2.2}
                      dot={{ r: 3 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="energy"
                      name="Energy"
                      stroke="#e8b878"
                      strokeWidth={2.2}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="pb-card-subtle p-6 text-center text-xs text-[var(--pb-text-muted)]">
                Save your first check-in to begin tracking mood and energy patterns across phases.
              </div>
            )}

            {/* Phase Averages */}
            {analytics && analytics.by_phase.length > 0 && (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-[var(--pb-border)]">
                {analytics.by_phase.map((p) => (
                  <div key={p.phase} className="pb-card-subtle p-2.5 text-center">
                    <div className="text-[10px] uppercase tracking-wider text-[var(--pb-text-muted)]">
                      {p.phase}
                    </div>
                    <div className="text-xs mt-1 text-[var(--pb-mauve)]">Mood {p.avg_mood}</div>
                    <div className="text-xs text-[var(--pb-champagne)]">Energy {p.avg_energy}</div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Top Recurring Symptoms */}
          <section className="pb-card p-6 space-y-3">
            <h3 className="font-editorial text-2xl">Symptom Frequency by Phase</h3>
            {analytics && analytics.top_symptoms.length > 0 ? (
              <div className="space-y-2.5">
                {analytics.top_symptoms.slice(0, 6).map((item) => {
                  const maxCount = analytics.top_symptoms[0]?.count || 1;
                  return (
                    <div key={item.symptom} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium">{item.symptom}</span>
                        <span className="text-[var(--pb-text-muted)]">
                          {item.count}×{' '}
                          {Object.keys(item.phases).length > 0 &&
                            `(${Object.entries(item.phases)
                              .map(([ph, c]) => `${ph}: ${c}`)
                              .join(', ')})`}
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-white/[0.06] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-[var(--pb-rose)] to-[var(--pb-mauve)]"
                          style={{ width: `${Math.max(12, (item.count / maxCount) * 100)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="text-xs text-[var(--pb-text-muted)]">
                Your most frequent symptoms and their associated cycle phases will appear here.
              </p>
            )}
          </section>
        </div>
      </div>

      {/* Symptom History List */}
      <section className="pb-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-editorial text-2xl">Journal History</h3>
          <span className="text-xs text-[var(--pb-text-muted)]">Latest {logs.length} entries</span>
        </div>

        {logs.length === 0 ? (
          <p className="text-xs text-[var(--pb-text-muted)]">No symptom entries recorded yet.</p>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {logs.map((entry) => (
              <div key={entry.id} className="pb-card-subtle p-4 space-y-2.5 flex flex-col justify-between">
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">{entry.log_date}</span>
                    <div className="flex items-center gap-1.5">
                      {entry.phase_snapshot && (
                        <span className="text-[10px] capitalize px-2 py-0.5 rounded-full bg-white/[0.06] text-[var(--pb-text-secondary)]">
                          {entry.phase_snapshot}
                          {entry.cycle_day_snapshot ? ` · D${entry.cycle_day_snapshot}` : ''}
                        </span>
                      )}
                      <button
                        type="button"
                        aria-label={`Delete entry for ${entry.log_date}`}
                        onClick={() => void handleDelete(entry.log_date)}
                        className="p-1 text-[var(--pb-text-muted)] hover:text-[#f59cb2] cursor-pointer"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {entry.symptoms.length > 0 ? (
                      entry.symptoms.map((sym) => (
                        <span
                          key={sym}
                          className="text-[11px] px-2 py-0.5 rounded-full bg-[var(--pb-rose-soft)] text-[#f7b3c4]"
                        >
                          {sym}
                        </span>
                      ))
                    ) : (
                      <span className="text-[11px] text-[var(--pb-text-muted)]">
                        Mood &amp; energy check-in
                      </span>
                    )}
                  </div>
                  {entry.notes && (
                    <p className="text-xs text-[var(--pb-text-secondary)] line-clamp-2">
                      {entry.notes}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-4 text-[11px] text-[var(--pb-text-muted)] pt-2 border-t border-[var(--pb-border)]">
                  <span>Mood: <strong className="text-[var(--pb-mauve)]">{entry.mood}/10</strong></span>
                  <span>Energy: <strong className="text-[var(--pb-champagne)]">{entry.energy}/10</strong></span>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
