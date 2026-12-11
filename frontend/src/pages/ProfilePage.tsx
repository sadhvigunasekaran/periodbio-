import { useEffect, useState, type FormEvent } from 'react';
import { BellOff, Check, Save, ShieldCheck, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { fetchProfile, updatePreferences, updateProfile } from '../lib/api';
import type { DietaryPreference, UserProfile } from '../lib/types';

const CM_PER_INCH = 2.54;
const KG_PER_LB = 0.45359237;

function formatDecimal(val: number): string {
  return String(Math.round(val * 10) / 10);
}

function cmToInches(cm: number): number {
  return Math.round((cm / CM_PER_INCH) * 10) / 10;
}

function inchesToCm(inches: number): number {
  return Math.round(inches * CM_PER_INCH * 10) / 10;
}

function kgToLbs(kg: number): number {
  return Math.round((kg / KG_PER_LB) * 10) / 10;
}

function lbsToKg(lbs: number): number {
  return Math.round(lbs * KG_PER_LB * 10) / 10;
}

const DIET_OPTIONS: { value: DietaryPreference; label: string }[] = [
  { value: 'indian_balanced', label: 'Indian Balanced' },
  { value: 'vegetarian', label: 'Vegetarian' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'vegan', label: 'Vegan' },
  { value: 'pescatarian', label: 'Pescatarian' },
  { value: 'general', label: 'General' },
];

export function ProfilePage({ onProfileUpdated }: { onProfileUpdated: () => void }) {
  const { authMode, refreshUserDisplayName } = useAuth();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [fullName, setFullName] = useState('');
  const [cycleLength, setCycleLength] = useState(28);
  const [periodLength, setPeriodLength] = useState(5);
  const [ageYears, setAgeYears] = useState('');
  // Stored in display units matching `unitSystem` (cm/kg when metric, in/lb when imperial)
  const [heightInput, setHeightInput] = useState('');
  const [weightInput, setWeightInput] = useState('');

  const [dietPref, setDietPref] = useState<DietaryPreference>('indian_balanced');
  const [unitSystem, setUnitSystem] = useState<'metric' | 'imperial'>('metric');
  const [showDisclaimers, setShowDisclaimers] = useState(true);
  const [remindersEnabled, setRemindersEnabled] = useState(false);

  useEffect(() => {
    fetchProfile()
      .then((p) => {
        const units = p.preferences.unit_system;
        setProfile(p);
        setFullName(p.full_name);
        setCycleLength(p.default_cycle_length);
        setPeriodLength(p.default_period_length);
        setAgeYears(p.age_years !== null ? String(p.age_years) : '');
        setHeightInput(
          p.height_cm !== null
            ? units === 'imperial'
              ? formatDecimal(cmToInches(p.height_cm))
              : formatDecimal(p.height_cm)
            : '',
        );
        setWeightInput(
          p.weight_kg !== null
            ? units === 'imperial'
              ? formatDecimal(kgToLbs(p.weight_kg))
              : formatDecimal(p.weight_kg)
            : '',
        );
        setDietPref(p.preferences.dietary_preference);
        setUnitSystem(units);
        setShowDisclaimers(p.preferences.show_scientific_disclaimers);
        setRemindersEnabled(p.preferences.cycle_reminders_enabled);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load profile.'))
      .finally(() => setLoading(false));
  }, []);

  function handleUnitSystemChange(nextUnit: 'metric' | 'imperial') {
    if (nextUnit === unitSystem) return;
    if (heightInput.trim() !== '' && Number.isFinite(Number(heightInput))) {
      const h = Number(heightInput);
      setHeightInput(formatDecimal(nextUnit === 'imperial' ? cmToInches(h) : inchesToCm(h)));
    }
    if (weightInput.trim() !== '' && Number.isFinite(Number(weightInput))) {
      const w = Number(weightInput);
      setWeightInput(formatDecimal(nextUnit === 'imperial' ? kgToLbs(w) : lbsToKg(w)));
    }
    setUnitSystem(nextUnit);
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setStatusMsg(null);

    const parsedHeight = heightInput.trim() !== '' ? Number(heightInput) : null;
    const parsedWeight = weightInput.trim() !== '' ? Number(weightInput) : null;

    const canonicalHeightCm =
      parsedHeight !== null
        ? unitSystem === 'imperial'
          ? inchesToCm(parsedHeight)
          : parsedHeight
        : null;
    const canonicalWeightKg =
      parsedWeight !== null
        ? unitSystem === 'imperial'
          ? lbsToKg(parsedWeight)
          : parsedWeight
        : null;

    if (canonicalHeightCm !== null && (canonicalHeightCm < 100 || canonicalHeightCm > 230)) {
      setError(
        unitSystem === 'imperial'
          ? 'Please enter a height between 39.4 and 90.5 inches (100–230 cm).'
          : 'Please enter a height between 100 and 230 cm.',
      );
      return;
    }
    if (canonicalWeightKg !== null && (canonicalWeightKg < 30 || canonicalWeightKg > 250)) {
      setError(
        unitSystem === 'imperial'
          ? 'Please enter a weight between 66.2 and 551.1 lb (30–250 kg).'
          : 'Please enter a weight between 30 and 250 kg.',
      );
      return;
    }

    setSaving(true);
    try {
      await updateProfile({
        full_name: fullName.trim() || 'Member',
        default_cycle_length: cycleLength,
        default_period_length: periodLength,
        age_years: ageYears ? Number(ageYears) : null,
        height_cm: canonicalHeightCm,
        weight_kg: canonicalWeightKg,
      });
      const updated = await updatePreferences({
        dietary_preference: dietPref,
        unit_system: unitSystem,
        show_scientific_disclaimers: showDisclaimers,
        cycle_reminders_enabled: remindersEnabled,
      });
      setProfile(updated);
      refreshUserDisplayName(updated.full_name);
      onProfileUpdated();
      setStatusMsg('Profile and wellness preferences saved.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update profile.');
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <div className="h-72 rounded-2xl bg-white/[0.04] animate-pulse" />;
  }

  const metricPreviewHeight =
    unitSystem === 'imperial' && heightInput.trim() !== '' && Number.isFinite(Number(heightInput))
      ? inchesToCm(Number(heightInput))
      : null;
  const metricPreviewWeight =
    unitSystem === 'imperial' && weightInput.trim() !== '' && Number.isFinite(Number(weightInput))
      ? lbsToKg(Number(weightInput))
      : null;

  return (
    <div className="space-y-6 pb-animate-in max-w-3xl">
      <div>
        <p className="text-xs uppercase tracking-[0.16em] text-[var(--pb-text-muted)]">
          Account &amp; Personalisation
        </p>
        <h1 className="font-editorial text-3xl sm:text-4xl mt-0.5">Profile &amp; Preferences</h1>
      </div>

      {error && (
        <div className="rounded-xl px-4 py-3 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
          {error}
        </div>
      )}
      {statusMsg && (
        <div className="rounded-xl px-4 py-3 text-xs bg-[#6aaa5e]/15 border border-[#6aaa5e]/40 text-[#9ce092] flex items-center gap-2">
          <Check size={14} /> {statusMsg}
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-5">
        <section className="pb-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-[var(--pb-rose)] font-medium">
              <User size={14} /> Personal &amp; Cycle Defaults
            </div>
            <span className="text-[11px] text-[var(--pb-text-muted)]">{profile?.email}</span>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            <div className="sm:col-span-3">
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Display Name
              </label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="pb-input"
              />
            </div>

            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Default Cycle Length (21–45d)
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

            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Default Period Length (2–10d)
              </label>
              <input
                type="number"
                min={2}
                max={10}
                value={periodLength}
                onChange={(e) => setPeriodLength(Number(e.target.value) || 5)}
                className="pb-input"
              />
            </div>

            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Dietary Preference
              </label>
              <select
                value={dietPref}
                onChange={(e) => setDietPref(e.target.value as DietaryPreference)}
                className="pb-input"
              >
                {DIET_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value} className="bg-[#151126]">
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </section>

        <section className="pb-card p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
            <div>
              <h2 className="font-editorial text-2xl">Optional BMR Estimation Inputs</h2>
              <p className="text-xs text-[var(--pb-text-muted)] mt-0.5">
                Leave blank to use PeriodBio&apos;s standard 1,700 kcal educational reference. If all
                three fields are entered, the Metabolic Speedometer uses the published Mifflin-St Jeor
                equation estimate.
              </p>
            </div>

            <div
              role="radiogroup"
              aria-label="Measurement unit system"
              className="inline-flex shrink-0 rounded-full p-1 bg-[#0c0a18] border border-[var(--pb-border)]"
            >
              <button
                type="button"
                role="radio"
                aria-checked={unitSystem === 'metric'}
                onClick={() => handleUnitSystemChange('metric')}
                className={`px-3 py-1 text-[11px] font-medium rounded-full transition-colors cursor-pointer ${
                  unitSystem === 'metric'
                    ? 'bg-[var(--pb-rose)] text-white'
                    : 'text-[var(--pb-text-secondary)] hover:text-white'
                }`}
              >
                Metric (cm/kg)
              </button>
              <button
                type="button"
                role="radio"
                aria-checked={unitSystem === 'imperial'}
                onClick={() => handleUnitSystemChange('imperial')}
                className={`px-3 py-1 text-[11px] font-medium rounded-full transition-colors cursor-pointer ${
                  unitSystem === 'imperial'
                    ? 'bg-[var(--pb-rose)] text-white'
                    : 'text-[var(--pb-text-secondary)] hover:text-white'
                }`}
              >
                Imperial (in/lb)
              </button>
            </div>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Age (years)
              </label>
              <input
                type="number"
                min={13}
                max={100}
                placeholder="Optional"
                value={ageYears}
                onChange={(e) => setAgeYears(e.target.value)}
                className="pb-input"
              />
            </div>
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                {unitSystem === 'imperial' ? 'Height (in)' : 'Height (cm)'}
              </label>
              <input
                type="number"
                step="0.1"
                min={unitSystem === 'imperial' ? 39.4 : 100}
                max={unitSystem === 'imperial' ? 90.5 : 230}
                placeholder={unitSystem === 'imperial' ? 'e.g. 64.5' : 'Optional'}
                value={heightInput}
                onChange={(e) => setHeightInput(e.target.value)}
                className="pb-input"
              />
            </div>
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                {unitSystem === 'imperial' ? 'Weight (lb)' : 'Weight (kg)'}
              </label>
              <input
                type="number"
                step="0.1"
                min={unitSystem === 'imperial' ? 66.2 : 30}
                max={unitSystem === 'imperial' ? 551.1 : 250}
                placeholder={unitSystem === 'imperial' ? 'e.g. 132.0' : 'Optional'}
                value={weightInput}
                onChange={(e) => setWeightInput(e.target.value)}
                className="pb-input"
              />
            </div>
          </div>

          {unitSystem === 'imperial' && (metricPreviewHeight !== null || metricPreviewWeight !== null) && (
            <p className="text-[11px] text-[var(--pb-text-muted)]">
              Converted to canonical metric for Mifflin-St Jeor calculation:{' '}
              {metricPreviewHeight !== null ? `${metricPreviewHeight} cm` : '—'} ·{' '}
              {metricPreviewWeight !== null ? `${metricPreviewWeight} kg` : '—'}
            </p>
          )}

          <div className="pt-3 border-t border-[var(--pb-border)] space-y-3 text-xs text-[var(--pb-text-secondary)]">
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                checked={showDisclaimers}
                onChange={(e) => setShowDisclaimers(e.target.checked)}
                className="accent-[var(--pb-rose)] mt-0.5"
              />
              <span>
                <span className="text-[var(--pb-text)] font-medium block">
                  Show detailed educational &amp; methodology notes
                </span>
                <span className="text-[11px] text-[var(--pb-text-muted)]">
                  Controls illustrative chart subtitles, methodology tags, and extended educational
                  notes on Dashboard and Nutrition views. Core medical safety and cycle-irregularity
                  notices always remain visible.
                </span>
              </span>
            </label>

            <div
              aria-disabled="true"
              className="flex items-start justify-between gap-3 rounded-xl px-3.5 py-2.5 bg-white/[0.02] border border-[var(--pb-border)] opacity-75"
            >
              <div className="flex items-start gap-2.5">
                <BellOff size={15} className="text-[var(--pb-text-muted)] shrink-0 mt-0.5" />
                <div>
                  <span className="text-[var(--pb-text-secondary)] font-medium block">
                    Cycle Reminders
                  </span>
                  <span className="text-[11px] text-[var(--pb-text-muted)]">
                    Automated period and phase notifications require email/push delivery
                    infrastructure that is not active yet.
                  </span>
                </div>
              </div>
              <span className="shrink-0 text-[10px] uppercase tracking-wider px-2.5 py-1 rounded-full bg-white/[0.05] border border-[var(--pb-border)] text-[var(--pb-champagne)]">
                Coming Soon
              </span>
            </div>
          </div>
        </section>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="inline-flex items-center gap-2 text-xs text-[var(--pb-text-muted)]">
            <ShieldCheck size={15} className="text-[var(--pb-teal)]" />
            Auth Mode:{' '}
            <strong className="text-[var(--pb-text)]">
              {authMode === 'supabase' ? 'Supabase Auth + RLS' : 'Local Dev JWT (SQLite)'}
            </strong>
          </div>
          <button type="submit" disabled={saving} className="pb-btn-primary">
            <Save size={15} /> {saving ? 'Saving...' : 'Save Preferences'}
          </button>
        </div>
      </form>
    </div>
  );
}
