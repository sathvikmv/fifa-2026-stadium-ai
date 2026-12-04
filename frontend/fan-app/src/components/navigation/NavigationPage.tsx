/**
 * StadiumIQ Fan App — Navigation Page
 * Indoor wayfinding, parking guidance, and queue status.
 */
import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  Map, MapPin, Navigation2, Car, Clock,
  Accessibility, ChevronRight, ArrowRight, Search,
} from 'lucide-react';
import { fanApi } from '../../api/client';
import { VENUE_ID } from '../../hooks/useVenue';
import toast from 'react-hot-toast';

const QUICK_DESTINATIONS = [
  { label: 'My Seat',          icon: '🪑', dest: 'Section 214, Row G, Seat 15' },
  { label: 'Nearest Restroom', icon: '🚻', dest: 'nearest restroom' },
  { label: 'First Aid',        icon: '🏥', dest: 'first aid post' },
  { label: 'Nearest Food',     icon: '🍔', dest: 'nearest food stand' },
  { label: 'Exit',             icon: '🚪', dest: 'nearest exit' },
  { label: 'AED',              icon: '💓', dest: 'nearest AED defibrillator' },
];

function QueueCard({ queue }: { queue: any }) {
  const color =
    queue.wait_minutes >= 20 ? '#ef4444' :
    queue.wait_minutes >= 10 ? '#f97316' : '#22c55e';
  return (
    <div className="glass rounded-xl px-4 py-3 flex items-center gap-3">
      <div
        className="w-2 h-8 rounded-full shrink-0"
        style={{ backgroundColor: color }}
        aria-hidden="true"
      />
      <div className="flex-1 min-w-0">
        <div className="text-sm font-medium text-white">{queue.gate_name}</div>
        <div className="text-xs text-slate-400">
          {queue.queue_length} fans · {queue.scans_per_minute.toFixed(0)}/min scan rate
        </div>
      </div>
      <div className="text-right shrink-0">
        <div className="text-sm font-bold" style={{ color }}>
          {queue.wait_minutes.toFixed(0)} min
        </div>
        <div className="text-[10px] text-slate-500">wait</div>
      </div>
    </div>
  );
}

export function NavigationPage() {
  const [from, setFrom] = useState('Current location');
  const [to, setTo]     = useState('');
  const [accessible, setAccessible] = useState(false);
  const [route, setRoute] = useState<any>(null);

  const { data: queues, isLoading: queuesLoading } = useQuery({
    queryKey: ['queues', VENUE_ID],
    queryFn: () => fanApi.getQueues(VENUE_ID),
    refetchInterval: 30_000,
  });

  const { data: parking } = useQuery({
    queryKey: ['parking', VENUE_ID],
    queryFn: () => fanApi.getParking(VENUE_ID),
    refetchInterval: 60_000,
  });

  const navMutation = useMutation({
    mutationFn: (destination: string) =>
      fanApi.navigate(VENUE_ID, {
        from_location: from,
        to_location: destination,
        accessibility_required: accessible,
      }),
    onSuccess: data => setRoute(data),
    onError: (err: Error) => toast.error(err.message),
  });

  const handleNavigate = (destination: string) => {
    setTo(destination);
    navMutation.mutate(destination);
  };

  return (
    <div className="flex flex-col gap-4 px-4 pt-12 pb-4">
      {/* Header */}
      <div className="flex items-center gap-2">
        <Map size={20} className="text-blue-400" aria-hidden="true" />
        <h1 className="text-lg font-bold text-white">Navigate</h1>
      </div>

      {/* Accessible toggle */}
      <label className="flex items-center gap-3 glass rounded-xl px-4 py-3 cursor-pointer">
        <Accessibility size={16} className="text-blue-400 shrink-0" aria-hidden="true" />
        <span className="text-sm text-slate-300 flex-1">Accessible route (lifts, ramps)</span>
        <div
          className={`w-10 h-5 rounded-full transition-colors relative ${accessible ? 'bg-violet-600' : 'bg-slate-700'}`}
          role="switch"
          aria-checked={accessible}
          onClick={() => setAccessible(!accessible)}
        >
          <div className={`absolute top-0.5 w-4 h-4 rounded-full bg-white transition-transform ${accessible ? 'translate-x-5' : 'translate-x-0.5'}`} />
        </div>
      </label>

      {/* Search destination */}
      <div className="relative">
        <Search size={16} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-500" aria-hidden="true" />
        <input
          value={to}
          onChange={e => setTo(e.target.value)}
          placeholder="Where do you want to go?"
          className="w-full glass rounded-2xl pl-10 pr-4 py-3.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-violet-500/60"
          aria-label="Navigation destination"
          onKeyDown={e => e.key === 'Enter' && to.trim() && handleNavigate(to.trim())}
        />
        {to.trim() && (
          <button
            onClick={() => handleNavigate(to.trim())}
            className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 rounded-lg bg-violet-600"
            aria-label="Get directions"
          >
            <ArrowRight size={14} className="text-white" aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Quick destinations */}
      <div>
        <h2 className="text-xs text-slate-500 uppercase tracking-wider mb-2">Quick Navigate</h2>
        <div className="grid grid-cols-3 gap-2">
          {QUICK_DESTINATIONS.map(d => (
            <motion.button
              key={d.label}
              whileTap={{ scale: 0.94 }}
              onClick={() => handleNavigate(d.dest)}
              className="glass rounded-xl p-3 flex flex-col items-center gap-1.5"
              aria-label={`Navigate to ${d.label}`}
            >
              <span className="text-2xl">{d.icon}</span>
              <span className="text-[11px] text-slate-300 text-center leading-tight">{d.label}</span>
            </motion.button>
          ))}
        </div>
      </div>

      {/* Route result */}
      <AnimatePresence>
        {route && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            className="glass rounded-2xl p-4 flex flex-col gap-3"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Navigation2 size={16} className="text-violet-400" aria-hidden="true" />
                <span className="text-sm font-semibold text-white">Route to {route.to_location}</span>
              </div>
              <div className="flex items-center gap-1 text-xs text-slate-400">
                <Clock size={12} aria-hidden="true" />
                <span>~{route.estimated_minutes?.toFixed(0)} min</span>
              </div>
            </div>

            {route.crowd_warning && (
              <div className="bg-yellow-950/40 border border-yellow-500/30 rounded-xl px-3 py-2 text-xs text-yellow-300">
                ⚠️ {route.crowd_warning}
              </div>
            )}

            <div className="flex flex-col gap-2">
              {(route.steps ?? []).map((step: any) => (
                <div key={step.step_number} className="flex gap-3 items-start">
                  <div className="w-6 h-6 rounded-full bg-violet-600/30 border border-violet-500/40 flex items-center justify-center text-[11px] text-violet-300 font-bold shrink-0 mt-0.5">
                    {step.step_number}
                  </div>
                  <div className="flex-1">
                    <p className="text-sm text-slate-200">{step.instruction}</p>
                    {step.landmark && (
                      <p className="text-xs text-slate-500 mt-0.5 flex items-center gap-1">
                        <MapPin size={10} aria-hidden="true" />{step.landmark}
                      </p>
                    )}
                    {step.accessibility_note && (
                      <p className="text-xs text-blue-400 mt-0.5">♿ {step.accessibility_note}</p>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-600 shrink-0">{step.distance_m}m</span>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Gate queues */}
      <div>
        <h2 className="text-xs text-slate-500 uppercase tracking-wider mb-2">Entry Gate Queues</h2>
        {queuesLoading ? (
          <div className="text-center text-slate-500 text-sm py-4">Loading queue data…</div>
        ) : (
          <div className="flex flex-col gap-2">
            {(Array.isArray(queues) ? queues : []).map((q: any) => (
              <QueueCard key={q.gate_id} queue={q} />
            ))}
          </div>
        )}
      </div>

      {/* Parking */}
      {parking && parking.length > 0 && (
        <div>
          <h2 className="text-xs text-slate-500 uppercase tracking-wider mb-2">Parking Availability</h2>
          <div className="flex flex-col gap-2">
            {(parking as any[]).slice(0, 3).map((lot: any) => {
              const color = lot.occupancy_pct >= 95 ? '#ef4444' : lot.occupancy_pct >= 80 ? '#f97316' : '#22c55e';
              return (
                <div key={lot.lot_id} className="glass rounded-xl px-4 py-3 flex items-center gap-3">
                  <Car size={16} className="text-slate-400 shrink-0" aria-hidden="true" />
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-medium text-white">{lot.lot_name}</div>
                    <div className="text-xs text-slate-400">
                      {lot.walking_minutes_to_gate} min walk · {lot.available_spaces} spaces
                    </div>
                  </div>
                  <span className="text-sm font-bold" style={{ color }}>
                    {lot.occupancy_pct.toFixed(0)}%
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
