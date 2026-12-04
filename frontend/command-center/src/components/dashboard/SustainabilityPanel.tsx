/**
 * StadiumIQ — Sustainability Panel
 */
import { RadialBarChart, RadialBar, ResponsiveContainer, Tooltip } from 'recharts';
import { Leaf, Zap, Droplets, Recycle } from 'lucide-react';
import { useStore } from '../../store/useStore';
import { useSustainabilityPolling } from '../../hooks/usePolling';

export function SustainabilityPanel() {
  const { sustainability } = useStore();
  useSustainabilityPolling();

  if (!sustainability) {
    return <div className="flex items-center justify-center h-64 text-slate-500 text-sm">Loading sustainability data…</div>;
  }

  const s = sustainability;
  const scoreData = [{ name: 'Score', value: s.sustainability_score, fill: '#22c55e' }];

  const metrics = [
    { icon: Zap, label: 'Energy Used', value: `${s.energy_consumption_mwh.toFixed(1)} MWh`, sub: `${s.renewable_pct.toFixed(0)}% renewable` },
    { icon: Leaf, label: 'Carbon Emitted', value: `${s.total_carbon_tco2e.toFixed(1)} tCO₂e`, sub: 'vs 160 tCO₂e target' },
    { icon: Droplets, label: 'Water Used', value: `${(s.water_consumption_liters / 1000).toFixed(0)} kL`, sub: `~${(s.water_consumption_liters / 67000).toFixed(1)}L per fan` },
    { icon: Recycle, label: 'Recycling Rate', value: `${s.recycling_rate_pct.toFixed(0)}%`, sub: 'of total waste diverted' },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex gap-6 flex-wrap">
        {/* Radial score */}
        <div className="flex flex-col items-center gap-1 bg-white/5 border border-white/10 rounded-2xl p-6 min-w-[180px]">
          <span className="text-xs text-slate-400 uppercase tracking-wide">Sustainability Score</span>
          <div className="relative w-32 h-32">
            <ResponsiveContainer width="100%" height="100%">
              <RadialBarChart cx="50%" cy="50%" innerRadius="60%" outerRadius="90%" data={scoreData} startAngle={90} endAngle={-270}>
                <RadialBar dataKey="value" cornerRadius={8} background={{ fill: 'rgba(255,255,255,0.05)' }} />
              </RadialBarChart>
            </ResponsiveContainer>
            <div className="absolute inset-0 flex items-center justify-center flex-col">
              <span className="text-3xl font-bold text-green-400">{s.sustainability_score.toFixed(0)}</span>
              <span className="text-[10px] text-slate-500">/ 100</span>
            </div>
          </div>
        </div>

        {/* Metrics grid */}
        <div className="grid grid-cols-2 gap-3 flex-1">
          {metrics.map(m => {
            const Icon = m.icon;
            return (
              <div key={m.label} className="bg-white/5 border border-white/10 rounded-xl p-4">
                <div className="flex items-center gap-2 mb-2">
                  <Icon size={14} className="text-green-400" aria-hidden="true" />
                  <span className="text-xs text-slate-400">{m.label}</span>
                </div>
                <div className="text-xl font-bold text-white">{m.value}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">{m.sub}</div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Solar generation bar */}
      <div className="bg-white/5 border border-white/10 rounded-xl p-4">
        <div className="flex justify-between text-xs text-slate-400 mb-2">
          <span>Solar Generation</span>
          <span className="text-yellow-400 font-medium">{s.solar_generation_kwh.toFixed(0)} kWh ({s.renewable_pct.toFixed(0)}%)</span>
        </div>
        <div className="h-2 bg-white/10 rounded-full" role="progressbar" aria-valuenow={s.renewable_pct} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-2 rounded-full bg-yellow-400 transition-all duration-700" style={{ width: `${s.renewable_pct}%` }} />
        </div>
      </div>
    </div>
  );
}
