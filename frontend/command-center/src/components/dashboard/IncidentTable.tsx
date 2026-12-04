/**
 * StadiumIQ — Incident Management Table
 */
import { useState } from 'react';
import { motion } from 'framer-motion';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { formatDistanceToNow } from 'date-fns';
import { Activity, CheckCircle, Clock, Siren } from 'lucide-react';
import { api } from '../../api/client';
import { useStore, type Incident, type AlertSeverity, type IncidentStatus } from '../../store/useStore';
import toast from 'react-hot-toast';

const SEV_COLORS: Record<AlertSeverity, string> = {
  INFO:      'text-blue-400 bg-blue-950/40',
  WARNING:   'text-yellow-400 bg-yellow-950/40',
  HIGH:      'text-orange-400 bg-orange-950/40',
  CRITICAL:  'text-red-400 bg-red-950/50',
  EMERGENCY: 'text-purple-300 bg-purple-950/50',
};

const STATUS_COLORS: Record<IncidentStatus, string> = {
  OPEN:       'text-red-400',
  RESPONDING: 'text-yellow-400',
  RESOLVED:   'text-green-400',
  CLOSED:     'text-slate-500',
};

export function IncidentTable() {
  const { venueId, incidents } = useStore();
  const [filter, setFilter] = useState<IncidentStatus | 'ALL'>('ALL');
  const queryClient = useQueryClient();

  const updateMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: IncidentStatus }) =>
      api.updateIncident(venueId, id, { status }),
    onSuccess: () => {
      toast.success('Incident updated');
      queryClient.invalidateQueries({ queryKey: ['incidents', venueId] });
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const filtered = filter === 'ALL' ? incidents : incidents.filter(i => i.status === filter);

  return (
    <div className="flex flex-col gap-4 h-full">
      <div className="flex items-center gap-3 flex-wrap">
        <div className="flex items-center gap-2">
          <Activity size={15} className="text-slate-400" aria-hidden="true" />
          <span className="text-sm font-semibold text-white">Incidents</span>
          <span className="text-[11px] text-slate-500">({incidents.length} total)</span>
        </div>
        <div className="flex gap-1 ml-auto flex-wrap">
          {(['ALL', 'OPEN', 'RESPONDING', 'RESOLVED'] as const).map(s => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={`text-[11px] px-2.5 py-1 rounded-lg transition-colors ${
                filter === s ? 'bg-white/20 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-y-auto flex flex-col gap-2 flex-1">
        {filtered.length === 0 && (
          <div className="flex items-center justify-center h-32 text-slate-500 text-sm">
            No incidents in this category
          </div>
        )}
        {filtered.map(inc => (
          <motion.div
            key={inc.incident_id}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="bg-white/5 border border-white/10 rounded-xl p-4 flex gap-3"
            role="article"
          >
            <Siren size={16} className="text-slate-400 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="flex-1 min-w-0">
              <div className="flex items-start justify-between gap-2 flex-wrap">
                <span className="text-sm font-medium text-white capitalize">
                  {inc.incident_type.toLowerCase().replace('_', ' ')} — {inc.location_description}
                </span>
                <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${SEV_COLORS[inc.severity]}`}>
                  {inc.severity}
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1 leading-relaxed">{inc.description}</p>
              {inc.ai_summary && (
                <p className="text-xs text-violet-300 mt-1 italic">{inc.ai_summary}</p>
              )}
              <div className="flex items-center gap-4 mt-2">
                <span className={`text-[11px] font-medium ${STATUS_COLORS[inc.status]}`}>
                  {inc.status}
                </span>
                <span className="text-[10px] text-slate-600">
                  {formatDistanceToNow(new Date(inc.created_at), { addSuffix: true })}
                </span>
              </div>
            </div>
            {/* Quick status update */}
            <div className="flex flex-col gap-1 shrink-0">
              {inc.status === 'OPEN' && (
                <button
                  onClick={() => updateMutation.mutate({ id: inc.incident_id, status: 'RESPONDING' })}
                  className="text-[10px] flex items-center gap-1 text-yellow-400 hover:text-yellow-300 transition-colors"
                  aria-label="Mark as responding"
                >
                  <Clock size={11} /> Respond
                </button>
              )}
              {inc.status !== 'RESOLVED' && inc.status !== 'CLOSED' && (
                <button
                  onClick={() => updateMutation.mutate({ id: inc.incident_id, status: 'RESOLVED' })}
                  className="text-[10px] flex items-center gap-1 text-green-400 hover:text-green-300 transition-colors"
                  aria-label="Mark as resolved"
                >
                  <CheckCircle size={11} /> Resolve
                </button>
              )}
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  );
}
