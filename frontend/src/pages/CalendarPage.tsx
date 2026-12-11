import { useCallback, useEffect, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Droplets,
  Pencil,
  Plus,
  Trash2,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { LogPeriodModal } from '../components/LogPeriodModal';
import { deletePeriodLog, fetchCalendarMonth, fetchPeriodLogs } from '../lib/api';
import { getLocalTodayIso } from '../lib/date';
import type { CalendarDay, CalendarMonth, CycleStatus, PeriodLog } from '../lib/types';

interface CalendarPageProps {
  cycleStatus: CycleStatus | null;
  onDataChanged: () => void;
}

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

function formatShortDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d).toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

export function CalendarPage({ cycleStatus, onDataChanged }: CalendarPageProps) {
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [calendar, setCalendar] = useState<CalendarMonth | null>(null);
  const [periods, setPeriods] = useState<PeriodLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [selectedDate, setSelectedDate] = useState<string | undefined>(undefined);
  const [editingLog, setEditingLog] = useState<PeriodLog | null>(null);

  const todayIso = getLocalTodayIso(now);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [calRes, periodsRes] = await Promise.all([
        fetchCalendarMonth(year, month),
        fetchPeriodLogs(),
      ]);
      setCalendar(calRes);
      setPeriods(periodsRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load cycle calendar.');
    } finally {
      setLoading(false);
    }
  }, [year, month]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  function changeMonth(delta: number) {
    const next = new Date(year, month - 1 + delta, 1);
    setYear(next.getFullYear());
    setMonth(next.getMonth() + 1);
  }

  function handleDayClick(day: CalendarDay) {
    if (day.day_date > todayIso) return;
    setEditingLog(null);
    setSelectedDate(day.day_date);
    setModalOpen(true);
  }

  async function handleDelete(periodId: string) {
    try {
      await deletePeriodLog(periodId);
      await loadData();
      onDataChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete period log.');
    }
  }

  const monthLabel = new Date(year, month - 1, 1).toLocaleDateString('en-IN', {
    month: 'long',
    year: 'numeric',
  });

  const firstWeekday = new Date(year, month - 1, 1).getDay();
  const leadingBlanks = Array.from({ length: firstWeekday });

  const chartData = (cycleStatus?.history.observed_cycle_lengths ?? []).map((len, idx) => ({
    cycle: `Cycle ${idx + 1}`,
    days: len,
  }));

  return (
    <div className="space-y-6 pb-animate-in">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-[var(--pb-text-muted)]">
            Cycle Visualisation &amp; History
          </p>
          <h1 className="font-editorial text-3xl sm:text-4xl mt-0.5">Cycle Calendar</h1>
        </div>
        <button
          type="button"
          onClick={() => {
            setEditingLog(null);
            setSelectedDate(todayIso);
            setModalOpen(true);
          }}
          className="pb-btn-primary text-xs py-2"
        >
          <Plus size={14} /> Log Period
        </button>
      </div>

      {error && (
        <div className="rounded-xl px-4 py-3 text-xs bg-[rgba(217,98,128,0.12)] border border-[rgba(217,98,128,0.4)] text-[#f59cb2]">
          {error}
        </div>
      )}

      {/* Calendar Card */}
      <section className="pb-card p-5 sm:p-7 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-label="Previous month"
              onClick={() => changeMonth(-1)}
              className="p-2 rounded-xl border border-[var(--pb-border)] hover:bg-white/[0.05] cursor-pointer"
            >
              <ChevronLeft size={16} />
            </button>
            <h2 className="font-editorial text-2xl min-w-[170px] text-center">{monthLabel}</h2>
            <button
              type="button"
              aria-label="Next month"
              onClick={() => changeMonth(1)}
              className="p-2 rounded-xl border border-[var(--pb-border)] hover:bg-white/[0.05] cursor-pointer"
            >
              <ChevronRight size={16} />
            </button>
            <button
              type="button"
              onClick={() => {
                setYear(now.getFullYear());
                setMonth(now.getMonth() + 1);
              }}
              className="pb-btn-secondary text-xs py-1.5 px-3 ml-1"
            >
              Today
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--pb-text-secondary)]">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-3 rounded bg-[#c04070]" /> Logged period
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-3 rounded border border-dashed border-[#e86b92] bg-[#c04070]/20" />{' '}
              Predicted period
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-3 rounded-full border border-[#d4a843] bg-[#d4a843]/20" /> Est.
              ovulation
            </span>
          </div>
        </div>

        {/* Weekday Headers */}
        <div className="grid grid-cols-7 gap-1.5 sm:gap-2 text-center text-[11px] uppercase tracking-wider text-[var(--pb-text-muted)]">
          {WEEKDAYS.map((w) => (
            <div key={w} className="py-1">
              {w}
            </div>
          ))}
        </div>

        {/* Day Grid */}
        {loading && !calendar ? (
          <div className="h-72 rounded-2xl bg-white/[0.03] animate-pulse" />
        ) : (
          <div className="grid grid-cols-7 gap-1.5 sm:gap-2">
            {leadingBlanks.map((_, i) => (
              <div key={`blank-${i}`} className="h-14 sm:h-20 rounded-xl bg-transparent" />
            ))}
            {calendar?.days.map((day) => {
              const dayNum = Number(day.day_date.slice(-2));
              const canClick = day.day_date <= todayIso;

              let cellStyle = 'bg-white/[0.025] border-[var(--pb-border)]';
              if (day.is_logged_period) {
                cellStyle = 'bg-[#c04070]/30 border-[#c04070] text-white';
              } else if (day.is_predicted_period) {
                cellStyle = 'bg-[#c04070]/10 border border-dashed border-[#e57399]/70';
              } else if (day.is_estimated_ovulation) {
                cellStyle = 'bg-[#d4a843]/12 border-[#d4a843]/55';
              }

              return (
                <button
                  key={day.day_date}
                  type="button"
                  disabled={!canClick}
                  onClick={() => handleDayClick(day)}
                  title={
                    canClick
                      ? `Click to log period starting ${day.day_date}`
                      : `Estimated Day ${day.cycle_day ?? '—'}`
                  }
                  className={`h-14 sm:h-20 rounded-xl p-1.5 sm:p-2 border flex flex-col justify-between text-left transition-all ${cellStyle} ${
                    day.is_today ? 'ring-2 ring-white/80' : ''
                  } ${canClick ? 'hover:border-[var(--pb-rose)] cursor-pointer' : 'cursor-default opacity-90'}`}
                >
                  <div className="flex items-center justify-between w-full">
                    <span className={`text-xs sm:text-sm font-medium ${day.is_today ? 'text-white' : ''}`}>
                      {dayNum}
                    </span>
                    {day.phase_color && (
                      <span
                        className="w-2 h-2 rounded-full"
                        style={{ backgroundColor: day.phase_color }}
                      />
                    )}
                  </div>
                  <div className="flex items-center justify-between w-full text-[9px] sm:text-[10px]">
                    <span className="text-[var(--pb-text-muted)]">
                      {day.cycle_day ? `D${day.cycle_day}` : ''}
                    </span>
                    {day.is_logged_period && <Droplets size={11} className="text-[#ff9ebb]" />}
                  </div>
                </button>
              );
            })}
          </div>
        )}

        <p className="text-[11px] text-[var(--pb-text-muted)]">
          Tip: Click any past or current date to log a period start. {calendar?.disclaimer}
        </p>
      </section>

      {/* Bottom Grid: Observed Cycle Lengths Chart + Period History Table */}
      <div className="grid lg:grid-cols-12 gap-5">
        <section className="pb-card p-6 lg:col-span-5 space-y-4">
          <div>
            <h3 className="font-editorial text-2xl">Cycle Length History</h3>
            <p className="text-xs text-[var(--pb-text-muted)]">
              Observed intervals between consecutive logged periods
            </p>
          </div>
          {chartData.length > 0 ? (
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                  <XAxis dataKey="cycle" stroke="#86729c" fontSize={11} tickLine={false} />
                  <YAxis stroke="#86729c" fontSize={11} domain={[18, 46]} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#151126',
                      border: '1px solid rgba(204,170,232,0.2)',
                      borderRadius: '12px',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="days" name="Cycle length (days)" fill="#d96280" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="pb-card-subtle p-6 text-center text-xs text-[var(--pb-text-muted)]">
              Log at least two period start dates to visualise your observed cycle-length trend and
              variability.
            </div>
          )}
        </section>

        <section className="pb-card p-6 lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-editorial text-2xl">Logged Periods</h3>
              <p className="text-xs text-[var(--pb-text-muted)]">
                {periods.length} {periods.length === 1 ? 'entry' : 'entries'} recorded
              </p>
            </div>
          </div>

          {periods.length === 0 ? (
            <div className="pb-card-subtle p-6 text-center text-xs text-[var(--pb-text-muted)]">
              No periods logged yet. Click <strong>Log Period</strong> above to add your first entry.
            </div>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {periods.map((p) => (
                <div
                  key={p.id}
                  className="pb-card-subtle p-3.5 flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2 text-sm font-medium">
                      <Droplets size={14} className="text-[var(--pb-rose)]" />
                      <span>{formatShortDate(p.start_date)}</span>
                      {p.end_date && (
                        <span className="text-xs text-[var(--pb-text-muted)] font-normal">
                          → {formatShortDate(p.end_date)} ({p.duration_days}d)
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 text-xs text-[var(--pb-text-muted)]">
                      <span className="capitalize px-2 py-0.5 rounded-full bg-white/[0.05] text-[var(--pb-text-secondary)]">
                        {p.flow_intensity} flow
                      </span>
                      {p.notes && <span className="truncate max-w-xs">{p.notes}</span>}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      aria-label="Edit period entry"
                      onClick={() => {
                        setEditingLog(p);
                        setModalOpen(true);
                      }}
                      className="p-2 rounded-lg text-[var(--pb-text-secondary)] hover:text-white hover:bg-white/[0.06] cursor-pointer"
                    >
                      <Pencil size={14} />
                    </button>
                    <button
                      type="button"
                      aria-label="Delete period entry"
                      onClick={() => void handleDelete(p.id)}
                      className="p-2 rounded-lg text-[var(--pb-text-muted)] hover:text-[#f59cb2] hover:bg-[rgba(217,98,128,0.12)] cursor-pointer"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      <LogPeriodModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSaved={() => {
          void loadData();
          onDataChanged();
        }}
        defaultDate={selectedDate}
        defaultCycleLength={cycleStatus?.effective_cycle_length ?? 28}
        editingLog={editingLog}
      />
    </div>
  );
}
