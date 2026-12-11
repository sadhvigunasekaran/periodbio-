import {
  Area,
  AreaChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { CycleStatus, PhaseWindow } from '../lib/types';

function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function describeArc(cx: number, cy: number, r: number, startAngle: number, endAngle: number) {
  const start = polarToCartesian(cx, cy, r, endAngle);
  const end = polarToCartesian(cx, cy, r, startAngle);
  const largeArc = endAngle - startAngle <= 180 ? '0' : '1';
  return `M ${start.x} ${start.y} A ${r} ${r} 0 ${largeArc} 0 ${end.x} ${end.y}`;
}

export function CycleRing({ cycle }: { cycle: CycleStatus }) {
  const cx = 110;
  const cy = 110;
  const r = 84;
  const total = Math.max(1, cycle.effective_cycle_length);

  // Current day marker angle
  const dayAngle = ((cycle.cycle_day - 0.5) / total) * 360;
  const marker = polarToCartesian(cx, cy, r, dayAngle);

  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 220 220" className="w-52 h-52 overflow-visible" role="img" aria-label={`Cycle Day ${cycle.cycle_day} of ${total}`}>
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="14" />

        {cycle.phase_windows.map((win: PhaseWindow) => {
          const startDeg = ((win.start_day - 1) / total) * 360 + 2;
          const endDeg = (win.end_day / total) * 360 - 2;
          if (endDeg <= startDeg) return null;
          const isCurrent = win.key === cycle.phase_key && cycle.has_period_data;
          return (
            <path
              key={win.key}
              d={describeArc(cx, cy, r, startDeg, endDeg)}
              fill="none"
              stroke={win.color}
              strokeWidth={isCurrent ? 16 : 12}
              strokeLinecap="round"
              opacity={isCurrent ? 1 : 0.45}
            />
          );
        })}

        {cycle.has_period_data && (
          <g>
            <circle cx={marker.x} cy={marker.y} r="11" fill={cycle.phase_color} opacity="0.3" />
            <circle cx={marker.x} cy={marker.y} r="6.5" fill="#ffffff" stroke={cycle.phase_color} strokeWidth="2.5" />
          </g>
        )}

        <text
          x={cx}
          y={cy - 14}
          textAnchor="middle"
          fill="var(--pb-text-muted)"
          fontSize="10"
          letterSpacing="1.6"
        >
          {cycle.has_period_data ? 'ESTIMATED DAY' : 'CYCLE RING'}
        </text>
        <text
          x={cx}
          y={cy + 20}
          textAnchor="middle"
          fill="var(--pb-text)"
          fontSize="40"
          fontFamily="var(--pb-font-serif)"
        >
          {cycle.has_period_data ? cycle.cycle_day : '—'}
        </text>
        <text
          x={cx}
          y={cy + 39}
          textAnchor="middle"
          fill="var(--pb-text-secondary)"
          fontSize="11"
        >
          of ~{total} days
        </text>
      </svg>

      {/* Proportional Phase Legend */}
      <div className="w-full mt-3 space-y-2">
        <div className="flex gap-1 h-2.5 rounded-full overflow-hidden">
          {cycle.phase_windows.map((win) => (
            <div
              key={win.key}
              style={{ flex: win.length, backgroundColor: win.color }}
              title={`${win.name}: Days ${win.start_day}–${win.end_day}`}
              className={`rounded-full transition-opacity ${
                win.key === cycle.phase_key && cycle.has_period_data ? 'opacity-100' : 'opacity-45'
              }`}
            />
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs">
          {cycle.phase_windows.map((win) => (
            <div
              key={win.key}
              className={`flex items-center gap-2 px-2.5 py-1.5 rounded-lg ${
                win.key === cycle.phase_key && cycle.has_period_data
                  ? 'bg-white/[0.06] text-white font-medium'
                  : 'text-[var(--pb-text-muted)]'
              }`}
            >
              <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: win.color }} />
              <span className="whitespace-nowrap">{win.name}</span>
              <span className="ml-auto text-[11px] opacity-75 whitespace-nowrap">
                D{win.start_day}–{win.end_day}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/**
 * Generates an illustrative relative textbook hormone profile scaled to the
 * user's dynamic phase windows (oestrogen, progesterone, LH — arbitrary 0–100 index).
 */
export function HormoneCurveChart({ cycle }: { cycle: CycleStatus }) {
  const total = cycle.effective_cycle_length;
  const ovWin = cycle.phase_windows.find((w) => w.key === 'ovulation');
  const ovPeak = ovWin ? ovWin.start_day : Math.max(10, total - 14);
  const lutMid = ovPeak + Math.round((total - ovPeak) * 0.5);

  const gaussian = (x: number, mu: number, sigma: number, amp: number) =>
    amp * Math.exp(-0.5 * Math.pow((x - mu) / sigma, 2));

  const data = Array.from({ length: total }, (_, idx) => {
    const day = idx + 1;
    const oestrogen = Math.min(
      100,
      Math.round(
        14 +
          gaussian(day, ovPeak - 1, Math.max(2.2, total * 0.09), 78) +
          gaussian(day, lutMid, Math.max(2.6, total * 0.12), 42),
      ),
    );
    const progesterone = Math.min(
      100,
      Math.round(
        8 + (day >= ovPeak ? gaussian(day, lutMid, Math.max(2.8, total * 0.14), 84) : 0),
      ),
    );
    const lh = Math.min(
      100,
      Math.round(10 + gaussian(day, ovPeak, 1.05, 86)),
    );
    return { day, oestrogen, progesterone, lh };
  });

  return (
    <div className="w-full h-52">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 10, left: -24, bottom: 0 }}>
          <defs>
            <linearGradient id="gradEstrogen" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#d96280" stopOpacity={0.38} />
              <stop offset="95%" stopColor="#d96280" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="gradProg" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#b485d8" stopOpacity={0.36} />
              <stop offset="95%" stopColor="#b485d8" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <XAxis
            dataKey="day"
            stroke="#86729c"
            fontSize={10}
            tickLine={false}
            axisLine={false}
            interval={Math.max(2, Math.floor(total / 7))}
            tickFormatter={(d: number) => `D${d}`}
          />
          <YAxis hide domain={[0, 105]} />
          <Tooltip
            contentStyle={{
              backgroundColor: '#151126',
              border: '1px solid rgba(204,170,232,0.2)',
              borderRadius: '12px',
              fontSize: '12px',
              color: '#f4eef8',
            }}
            labelFormatter={(d) => `Estimated Cycle Day ${d}`}
          />
          <Area
            type="monotone"
            dataKey="oestrogen"
            name="Oestrogen (rel.)"
            stroke="#d96280"
            strokeWidth={2}
            fill="url(#gradEstrogen)"
          />
          <Area
            type="monotone"
            dataKey="progesterone"
            name="Progesterone (rel.)"
            stroke="#b485d8"
            strokeWidth={2}
            fill="url(#gradProg)"
          />
          <Area
            type="monotone"
            dataKey="lh"
            name="LH Surge (rel.)"
            stroke="#e8b878"
            strokeWidth={1.6}
            strokeDasharray="4 3"
            fill="none"
          />
          {cycle.has_period_data && (
            <ReferenceLine
              x={cycle.cycle_day}
              stroke="#ffffff"
              strokeWidth={1.5}
              strokeDasharray="3 3"
            />
          )}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
