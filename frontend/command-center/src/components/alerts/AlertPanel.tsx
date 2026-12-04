/**
 * StadiumIQ — Alert Panel
 * Live feed of unacknowledged operational alerts with severity filtering.
 */
import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Bell, BellOff, CheckCircle, AlertTriangle, AlertOctagon, Info, Siren } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { formatDistanceToNow } from 'date-fns';
import { useStore, type ActiveAlert, type AlertSeverity } from '../../store/useStore';
import { useAlertsPolling } from '../../hooks/usePolling';
import { api } from '../../api/client';
import toast from 'react-hot-toast';

const SEVERITY_CONFIG: Record<AlertSeverity, { icon: React.FC<any>; color: string; bg: string; label: string }> = {
  INFO:      { icon: Info,         color: 'text-blue-400',   bg: 'bg-blue-950/40 border-blue-500/30',    label: 'Info' },
  WARNING:   { icon: AlertTriangle,color: 'text-yellow-400', bg: 'bg-yellow-950/40 border-yellow-500/30', label: 'Warning' },
  HIGH:      { icon: AlertOctagon, color: 'text-orange-400', bg: 'bg-orange-950/40 border-orange-500/30', label: 'High' },
  CRITICAL:  { icon: Siren,        color: 'text-red-400',    bg: 'bg-red-950/50 border-red-500/40',       label: 'Critical' },
  EMERGENCY: { icon: Siren,        color: 'text-purple-300', bg: 'bg-purple-950/60 border-purple-400/60', label: 'Emergency' },
};

const SEVERITY_ORDER: AlertSeverity[] = ['EMERGENCY', 'CRITICAL', 'HIGH', 'WARNING', 'INFO'];

function AlertCard({ alert, onAck }: { alert: ActiveAlert; onAck: (id: string) => void }) {
  const cfg = SEVERITY_CONFIG[alert.severity] ?? SEVERITY_CONFIG.INFO;
  const Icon = cfg.icon;
  const timeAgo = formatDistanceToNow(new Date(alert.created_at), { addSuffix: true });

  return (
    <motion.div
      layout
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -20, height: 0 }}
      className={`rounded-xl border p-3 flex gap-3 ${cfg.bg}`}
      role="article"
      aria-label={`${cfg.label} alert: ${alert.title}`}
    >
      <Icon size={18} className={`${cfg.color} shrink-0 mt-0.5`} aria-hidden="true" />

      <div className="flex-1 min-w-0">
        <div className="flex items-start justify-between gap-2">
          <span className="text-sm font-semibold text-white leading-tight">{alert.title}</span>
          <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded shrink-0 ${cfg.color} bg-white/10`}>
            {alert.severity}
          </span>
        </div>
        <p className="text-xs text-slate-300 mt-1 leading-relaxed">{alert.message}</p>
        <div className="flex items-center justify-between mt-2">
          <span className="text-[10px] text-slate-500">{timeAgo}</span>
          {alert.zone_id && (
            <span className="text-[10px] text-slate-500 font-mono">
              Zone: {alert.zone_id}
            </span>
          )}
          <button
            onClick={() => onAck(alert.alert_id)}
            className="flex items-center gap-1 text-[11px] text-slate-400 hover:text-green-400 transition-colors"
            aria-label={`Acknowledge alert: ${alert.title}`}
          >
            <CheckCircle size={12} />
            Acknowledge
          </button>
        </div>
      </div>
    </motion.div>
  );
}

export function AlertPanel() {
  const { venueId, alerts, acknowledgeAlert } = useStore();
  const [filter, setFilter] = useState<AlertSeverity | 'ALL'>('ALL');
  useAlertsPolling();

  const queryClient = useQueryClient();
  const ackMutation = useMutation({
    mutationFn: (alertId: string) =>
      api.acknowledgeAlert(venueId, alertId, 'operator'),
    onSuccess: (_, alertId) => {
      acknowledgeAlert(alertId);
      toast.success('Alert acknowledged');
      queryClient.invalidateQueries({ queryKey: ['alerts', venueId] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const unacked = alerts.filter(a => !a.acknowledged);
  const filtered = filter === 'ALL'
    ? unacked
    : unacked.filter(a => a.severity === filter);

  const sortedAlerts = [...filtered].sort((a, b) =>
    SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity)
  );

  const countBySeverity = SEVERITY_ORDER.reduce((acc, sev) => {
    acc[sev] = unacked.filter(a => a.severity === sev).length;
    return acc;
  }, {} as Record<AlertSeverity, number>);

  return (
    <div className="flex flex-col gap-3 h-full">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bell size={16} className="text-slate-400" aria-hidden="true" />
          <span className="text-sm font-semibold text-white">Active Alerts</span>
          {unacked.length > 0 && (
            <span className="bg-red-500 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full">
              {unacked.length}
            </span>
          )}
        </div>
      </div>

      {/* Severity filter tabs */}
      <div className="flex gap-1 flex-wrap">
        <button
          onClick={() => setFilter('ALL')}
          className={`text-[11px] px-2 py-1 rounded-lg transition-colors ${
            filter === 'ALL' ? 'bg-white/20 text-white' : 'text-slate-400 hover:text-white'
          }`}
        >
          All ({unacked.length})
        </button>
        {SEVERITY_ORDER.map(sev => {
          const count = countBySeverity[sev];
          if (count === 0) return null;
          const cfg = SEVERITY_CONFIG[sev];
          return (
            <button
              key={sev}
              onClick={() => setFilter(sev)}
              className={`text-[11px] px-2 py-1 rounded-lg transition-colors ${
                filter === sev ? 'bg-white/20 text-white' : `${cfg.color} hover:text-white`
              }`}
            >
              {cfg.label} ({count})
            </button>
          );
        })}
      </div>

      {/* Alert list */}
      <div className="flex flex-col gap-2 overflow-y-auto flex-1 pr-1">
        <AnimatePresence mode="popLayout">
          {sortedAlerts.length === 0 ? (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex flex-col items-center justify-center gap-2 py-10 text-slate-500"
            >
              <BellOff size={28} className="text-slate-600" aria-hidden="true" />
              <span className="text-sm">No active alerts</span>
            </motion.div>
          ) : (
            sortedAlerts.map(alert => (
              <AlertCard
                key={alert.alert_id}
                alert={alert}
                onAck={(id) => ackMutation.mutate(id)}
              />
            ))
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
