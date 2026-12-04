/**
 * StadiumIQ — Parking Panel
 */
import { Car, MapPin, Clock } from 'lucide-react';
import { useStore } from '../../store/useStore';
import { useParkingPolling } from '../../hooks/usePolling';

export function ParkingPanel() {
  const { parking } = useStore();
  useParkingPolling();

  if (parking.length === 0) {
    return <div className="flex items-center justify-center h-64 text-slate-500 text-sm">Loading parking data…</div>;
  }

  return (
    <div className="flex flex-col gap-3">
      {parking.map(lot => {
        const pct = lot.occupancy_pct;
        const color = pct >= 95 ? '#ef4444' : pct >= 80 ? '#f97316' : '#22c55e';
        return (
          <div key={lot.lot_id} className="bg-white/5 border border-white/10 rounded-xl p-4">
            <div className="flex items-start justify-between gap-2 mb-3">
              <div className="flex items-center gap-2">
                <Car size={15} className="text-slate-400" aria-hidden="true" />
                <span className="text-sm font-semibold text-white">{lot.lot_name}</span>
              </div>
              <span className="text-sm font-bold" style={{ color }}>
                {lot.available_spaces.toLocaleString()} free
              </span>
            </div>

            <div className="h-1.5 bg-white/10 rounded-full mb-2" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
              <div className="h-1.5 rounded-full transition-all duration-700" style={{ width: `${pct}%`, backgroundColor: color }} />
            </div>

            <div className="flex items-center gap-4 text-[11px] text-slate-500">
              <span>{pct.toFixed(0)}% occupied</span>
              <span className="flex items-center gap-1">
                <MapPin size={10} aria-hidden="true" />
                {lot.walking_minutes_to_gate} min walk
              </span>
              <span>{lot.total_spaces.toLocaleString()} total</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
