/**
 * StadiumIQ — Top Metrics Bar
 * Live KPI strip shown across the top of the Command Center.
 */
import { motion } from 'framer-motion';
import { Users, AlertTriangle, Zap, Leaf, Car, Thermometer } from 'lucide-react';
import { useStore } from '../../store/useStore';
import { useMatchPolling, useSustainabilityPolling, useParkingPolling } from '../../hooks/usePolling';

interface MetricProps {
  icon: React.FC<{ size?: number; className?: string }>;
  label: string;
  value: string;
  sub?: string;
  status?: 'good' | 'warn' | 'critical' | 'neutral';
}

function Metric({ icon: Icon, label, value, sub, status = 'neutral' }: MetricProps) {
  const statusColor = {
    good:     'text-green-400',
    warn:     'text-yellow-400',
    critical: 'text-red-400',
    neutral:  'text-white',
  }[status];

  return (
    <motion.div
      whileHover={{ scale: 1.02 }}
      className="flex items-center gap-3 bg-white/5 border border-white/10 rounded-xl px-4 py-3 flex-1 min-w-[140px]"
    >
      <div className="p-2 rounded-lg bg-white/8">
        <Icon size={16} className="text-slate-300" aria-hidden="true" />
      </div>
      <div>
        <div className={`text-lg font-bold leading-none ${statusColor}`}>{value}</div>
        <div className="text-[11px] text-slate-400 mt-0.5">{label}</div>
        {sub && <div className="text-[10px] text-slate-600">{sub}</div>}
      </div>
    </motion.div>
  );
}

export function MetricsBar() {
  const { zones, alerts, match, sustainability, parking } = useStore();
  useMatchPolling();
  useSustainabilityPolling();
  useParkingPolling();

  const totalPeople = zones.reduce((s, z) => s + z.people_count, 0);
  const totalCapacity = zones.reduce((s, z) => s + z.capacity, 0);
  const occupancyPct = totalCapacity > 0 ? Math.round((totalPeople / totalCapacity) * 100) : 0;

  const unackedAlerts = alerts.filter(a => !a.acknowledged);
  const criticalAlerts = unackedAlerts.filter(a => ['CRITICAL', 'EMERGENCY'].includes(a.severity));

  const totalAvailableParking = parking.reduce((s, l) => s + l.available_spaces, 0);

  const matchScore = match
    ? `${match.home_score}–${match.away_score}`
    : '—';
  const matchLabel = match
    ? `${match.home_team} vs ${match.away_team} ${match.minute ? `(${match.minute}')` : ''}`
    : 'No live match';

  return (
    <div
      className="flex gap-3 overflow-x-auto pb-1"
      role="region"
      aria-label="Live operational metrics"
    >
      <Metric
        icon={Users}
        label="Attendance"
        value={totalPeople > 0 ? totalPeople.toLocaleString() : '—'}
        sub={totalPeople > 0 ? `${occupancyPct}% capacity` : undefined}
        status={occupancyPct > 95 ? 'warn' : 'good'}
      />
      <Metric
        icon={AlertTriangle}
        label="Active Alerts"
        value={String(unackedAlerts.length)}
        sub={criticalAlerts.length > 0 ? `${criticalAlerts.length} critical` : 'None critical'}
        status={criticalAlerts.length > 0 ? 'critical' : unackedAlerts.length > 3 ? 'warn' : 'good'}
      />
      <Metric
        icon={Zap}
        label="Energy"
        value={sustainability ? `${sustainability.energy_consumption_mwh.toFixed(1)} MWh` : '—'}
        sub={sustainability ? `${sustainability.renewable_pct.toFixed(0)}% renewable` : undefined}
        status={
          sustainability
            ? sustainability.renewable_pct > 30 ? 'good' : sustainability.renewable_pct > 15 ? 'warn' : 'critical'
            : 'neutral'
        }
      />
      <Metric
        icon={Leaf}
        label="Sustainability"
        value={sustainability ? `${sustainability.sustainability_score.toFixed(0)}/100` : '—'}
        sub={sustainability ? `${sustainability.total_carbon_tco2e.toFixed(1)} tCO₂e` : undefined}
        status={
          sustainability
            ? sustainability.sustainability_score > 70 ? 'good' : sustainability.sustainability_score > 50 ? 'warn' : 'critical'
            : 'neutral'
        }
      />
      <Metric
        icon={Car}
        label="Parking Free"
        value={parking.length > 0 ? totalAvailableParking.toLocaleString() : '—'}
        sub={parking.length > 0 ? `${parking.length} lots monitored` : undefined}
        status={totalAvailableParking < 100 ? 'critical' : totalAvailableParking < 500 ? 'warn' : 'good'}
      />
      <Metric
        icon={Thermometer}
        label="Live Match"
        value={matchScore}
        sub={matchLabel}
        status="neutral"
      />
    </div>
  );
}
