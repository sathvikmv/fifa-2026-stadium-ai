/**
 * StadiumIQ Fan App — More Page
 * Parking, sustainability score, report an issue, settings.
 */
import { useState } from 'react';
import { motion } from 'framer-motion';
import { useQuery, useMutation } from '@tanstack/react-query';
import {
  Car, Leaf, AlertCircle, Settings, ChevronRight,
  Globe, Zap, Droplets, Recycle, Send,
} from 'lucide-react';
import { fanApi } from '../api/client';
import { VENUE_ID } from '../hooks/useVenue';
import toast from 'react-hot-toast';

function SustainabilityCard() {
  const { data } = useQuery({
    queryKey: ['sustainability', VENUE_ID],
    queryFn: () => fanApi.getSustainability(VENUE_ID),
    refetchInterval: 60_000,
  });

  if (!data) return null;

  const score = data.sustainability_score;
  const scoreColor = score >= 70 ? '#22c55e' : score >= 50 ? '#f97316' : '#ef4444';

  return (
    <div className="glass rounded-2xl p-4 flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Leaf size={16} className="text-green-400" aria-hidden="true" />
          <span className="text-sm font-semibold text-white">Sustainability Score</span>
        </div>
        <span className="text-2xl font-black" style={{ color: scoreColor }}>
          {score.toFixed(0)}<span className="text-sm text-slate-500">/100</span>
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2">
        {[
          { icon: Zap, label: 'Energy', value: `${data.energy_consumption_mwh.toFixed(1)} MWh`, color: '#fbbf24' },
          { icon: Leaf, label: 'Carbon', value: `${data.total_carbon_tco2e.toFixed(1)} tCO₂e`, color: '#22c55e' },
          { icon: Droplets, label: 'Water', value: `${(data.water_consumption_liters / 1000).toFixed(0)} kL`, color: '#60a5fa' },
          { icon: Recycle, label: 'Recycled', value: `${data.recycling_rate_pct.toFixed(0)}%`, color: '#34d399' },
        ].map(m => {
          const Icon = m.icon;
          return (
            <div key={m.label} className="bg-white/5 rounded-xl p-3">
              <div className="flex items-center gap-1.5 mb-1">
                <Icon size={12} style={{ color: m.color }} aria-hidden="true" />
                <span className="text-[11px] text-slate-400">{m.label}</span>
              </div>
              <span className="text-sm font-bold text-white">{m.value}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function ReportIssueForm() {
  const [desc, setDesc] = useState('');
  const [type, setType] = useState('OTHER');
  const [sent, setSent] = useState(false);

  const reportMutation = useMutation({
    mutationFn: () =>
      fanApi.reportIncident({
        venue_id: VENUE_ID,
        incident_type: type,
        location_description: 'Fan-reported via app',
        description: desc,
        severity: 'HIGH',
      }),
    onSuccess: () => {
      setSent(true);
      setDesc('');
      toast.success('Report sent — thank you! Staff have been notified.');
    },
    onError: (err: Error) => toast.error(err.message),
  });

  if (sent) {
    return (
      <div className="glass rounded-2xl p-4 text-center">
        <div className="text-3xl mb-2">✅</div>
        <p className="text-sm text-slate-300">Report received. Our team is on it.</p>
        <button
          className="mt-3 text-xs text-violet-400 underline"
          onClick={() => setSent(false)}
        >
          Report another issue
        </button>
      </div>
    );
  }

  return (
    <div className="glass rounded-2xl p-4 flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <AlertCircle size={16} className="text-orange-400" aria-hidden="true" />
        <span className="text-sm font-semibold text-white">Report an Issue</span>
      </div>

      <select
        value={type}
        onChange={e => setType(e.target.value)}
        className="glass rounded-xl px-3 py-2.5 text-sm text-white focus:outline-none bg-transparent"
        aria-label="Issue type"
      >
        <option value="MEDICAL"  style={{ background: '#1e293b' }}>Medical emergency</option>
        <option value="SECURITY" style={{ background: '#1e293b' }}>Security concern</option>
        <option value="CROWD"    style={{ background: '#1e293b' }}>Crowd / overcrowding</option>
        <option value="OTHER"    style={{ background: '#1e293b' }}>Other</option>
      </select>

      <textarea
        value={desc}
        onChange={e => setDesc(e.target.value)}
        placeholder="Describe the issue and your current location…"
        rows={3}
        className="glass rounded-xl px-3 py-2.5 text-sm text-white placeholder-slate-500 resize-none focus:outline-none"
        aria-label="Issue description"
      />

      <motion.button
        whileTap={{ scale: 0.96 }}
        onClick={() => desc.trim() && reportMutation.mutate()}
        disabled={!desc.trim() || reportMutation.isPending}
        className="flex items-center justify-center gap-2 py-3 rounded-xl bg-orange-600 text-white text-sm font-semibold disabled:opacity-50 transition-opacity"
      >
        <Send size={14} aria-hidden="true" />
        {reportMutation.isPending ? 'Sending…' : 'Send Report'}
      </motion.button>
    </div>
  );
}

const SETTINGS_ROWS = [
  { icon: Globe, label: 'Language', value: 'English (auto-detected)' },
  { icon: Settings, label: 'Accessibility', value: 'Wheelchair routing off' },
  { icon: Leaf, label: 'Dietary preferences', value: 'None set' },
];

export function MorePage() {
  return (
    <div className="flex flex-col gap-4 px-4 pt-12 pb-6">
      <h1 className="text-lg font-bold text-white">More</h1>

      {/* Sustainability */}
      <SustainabilityCard />

      {/* Report issue */}
      <ReportIssueForm />

      {/* Settings */}
      <div className="glass rounded-2xl overflow-hidden">
        {SETTINGS_ROWS.map((row, i) => {
          const Icon = row.icon;
          return (
            <button
              key={row.label}
              className={`w-full flex items-center gap-3 px-4 py-3.5 text-left hover:bg-white/8 transition-colors ${
                i < SETTINGS_ROWS.length - 1 ? 'border-b border-white/8' : ''
              }`}
              aria-label={`${row.label}: ${row.value}`}
            >
              <Icon size={16} className="text-slate-400 shrink-0" aria-hidden="true" />
              <div className="flex-1">
                <div className="text-sm text-white">{row.label}</div>
                <div className="text-xs text-slate-500">{row.value}</div>
              </div>
              <ChevronRight size={14} className="text-slate-600 shrink-0" aria-hidden="true" />
            </button>
          );
        })}
      </div>

      <p className="text-center text-xs text-slate-600 mt-2">
        StadiumIQ v1.0 · FIFA World Cup 2026<br />
        Powered by Gemini 2.5 Pro · Google Cloud
      </p>
    </div>
  );
}
