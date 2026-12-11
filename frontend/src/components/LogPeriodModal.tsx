import { useEffect, useState, type FormEvent } from 'react';
import { createPortal } from 'react-dom';
import { Droplets, X } from 'lucide-react';
import { logPeriod, updatePeriodLog } from '../lib/api';
import { getLocalTodayIso } from '../lib/date';
import type { FlowIntensity, PeriodLog } from '../lib/types';

interface LogPeriodModalProps {
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
  defaultDate?: string;
  defaultCycleLength?: number;
  editingLog?: PeriodLog | null;
}

const FLOW_OPTIONS: { value: FlowIntensity; label: string }[] = [
  { value: 'spotting', label: 'Spotting' },
  { value: 'light', label: 'Light' },
  { value: 'moderate', label: 'Moderate' },
  { value: 'heavy', label: 'Heavy' },
];

export function LogPeriodModal({
  open,
  onClose,
  onSaved,
  defaultDate,
  defaultCycleLength = 28,
  editingLog = null,
}: LogPeriodModalProps) {
  const todayIso = getLocalTodayIso();
  const [startDate, setStartDate] = useState(defaultDate || todayIso);
  const [endDate, setEndDate] = useState('');
  const [flowIntensity, setFlowIntensity] = useState<FlowIntensity>('moderate');
  const [notes, setNotes] = useState('');
  const [cycleLength, setCycleLength] = useState(defaultCycleLength);
  const [updateDefaultLength, setUpdateDefaultLength] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (editingLog) {
      setStartDate(editingLog.start_date);
      setEndDate(editingLog.end_date ?? '');
      setFlowIntensity(editingLog.flow_intensity);
      setNotes(editingLog.notes ?? '');
      setUpdateDefaultLength(false);
    } else {
      setStartDate(defaultDate || todayIso);
      setEndDate('');
      setFlowIntensity('moderate');
      setNotes('');
      setCycleLength(defaultCycleLength);
      setUpdateDefaultLength(false);
    }
  }, [open, editingLog, defaultDate, defaultCycleLength, todayIso]);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (endDate && endDate < startDate) {
      setError('End date cannot be earlier than start date.');
      return;
    }

    setSaving(true);
    try {
      if (editingLog) {
        await updatePeriodLog(editingLog.id, {
          end_date: endDate || null,
          flow_intensity: flowIntensity,
          notes: notes.trim() || null,
        });
      } else {
        await logPeriod({
          start_date: startDate,
          end_date: endDate || null,
          flow_intensity: flowIntensity,
          notes: notes.trim() || null,
          cycle_length_override: updateDefaultLength ? cycleLength : null,
        });
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save period log.');
    } finally {
      setSaving(false);
    }
  }

  return createPortal(
    <div
      className="fixed inset-0 z-50 overflow-y-auto bg-black/70 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="log-period-title"
      onClick={onClose}
    >
      <div className="flex min-h-full items-end sm:items-center justify-center p-0 sm:p-6">
        <div
          className="w-full sm:max-w-md pb-card rounded-b-none sm:rounded-2xl p-5 sm:p-6 my-auto max-h-[90vh] overflow-y-auto pb-animate-in"
          onClick={(e) => e.stopPropagation()}
        >
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-2.5">
            <span className="p-2 rounded-xl bg-[var(--pb-rose-soft)] text-[var(--pb-rose)]">
              <Droplets size={18} />
            </span>
            <div>
              <h3 id="log-period-title" className="font-editorial text-2xl leading-none">
                {editingLog ? 'Update Period Entry' : 'Log Period'}
              </h3>
              <p className="text-[11px] text-[var(--pb-text-muted)] mt-0.5">
                Recalibrates phase &amp; next-period estimates
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-[var(--pb-text-muted)] hover:text-white hover:bg-white/[0.06] cursor-pointer"
          >
            <X size={18} />
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-xl px-3.5 py-2.5 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                Start date
              </label>
              <input
                type="date"
                required
                disabled={Boolean(editingLog)}
                max={todayIso}
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="pb-input disabled:opacity-60"
              />
            </div>
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
                End date (optional)
              </label>
              <input
                type="date"
                min={startDate}
                max={todayIso}
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="pb-input"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
              Flow intensity
            </label>
            <div className="grid grid-cols-4 gap-2">
              {FLOW_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setFlowIntensity(opt.value)}
                  className={`py-2 rounded-xl text-xs border transition-colors cursor-pointer ${
                    flowIntensity === opt.value
                      ? 'bg-[var(--pb-rose-soft)] border-[var(--pb-rose)] text-white font-medium'
                      : 'bg-white/[0.03] border-[var(--pb-border)] text-[var(--pb-text-secondary)] hover:border-white/25'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          {!editingLog && (
            <div className="rounded-xl p-3 bg-white/[0.025] border border-[var(--pb-border)] space-y-2.5">
              <label className="flex items-center gap-2 text-xs text-[var(--pb-text-secondary)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={updateDefaultLength}
                  onChange={(e) => setUpdateDefaultLength(e.target.checked)}
                  className="accent-[var(--pb-rose)]"
                />
                Also update my default cycle length setting
              </label>
              {updateDefaultLength && (
                <div className="flex items-center gap-3">
                  <input
                    type="number"
                    min={21}
                    max={45}
                    value={cycleLength}
                    onChange={(e) => setCycleLength(Number(e.target.value) || 28)}
                    className="pb-input max-w-[110px]"
                  />
                  <span className="text-xs text-[var(--pb-text-muted)]">days (21–45)</span>
                </div>
              )}
            </div>
          )}

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)] mb-1.5">
              Notes (optional)
            </label>
            <textarea
              rows={2}
              maxLength={500}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Mild cramps on day 1, started in morning..."
              className="pb-input resize-none"
            />
          </div>

          <div className="flex gap-2.5 pt-1">
            <button type="button" onClick={onClose} className="pb-btn-secondary flex-1">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="pb-btn-primary flex-1">
              {saving ? 'Saving...' : editingLog ? 'Save Changes' : 'Save Period'}
            </button>
          </div>
        </form>
        </div>
      </div>
    </div>,
    document.body,
  );
}
