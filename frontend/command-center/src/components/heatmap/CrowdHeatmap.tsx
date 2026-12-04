/**
 * StadiumIQ — Crowd Heatmap Component
 * Renders live zone density as an interactive colour-coded grid overlay.
 * Uses Google Maps Platform with custom GeoJSON overlays.
 */
import { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Users, TrendingUp, TrendingDown, Minus, AlertTriangle } from 'lucide-react';
import { useStore, type ZoneDensity } from '../../store/useStore';
import { useHeatmapPolling } from '../../hooks/usePolling';

// Fruin level → colour mapping
const FRUIN_COLORS: Record<string, string> = {
  A: '#22c55e',   // green
  B: '#84cc16',   // lime
  C: '#eab308',   // yellow
  D: '#f97316',   // orange
  E: '#ef4444',   // red
  F: '#7c3aed',   // purple (critical)
};

const FRUIN_LABELS: Record<string, string> = {
  A: 'Free Flow',
  B: 'Restricted',
  C: 'Constrained',
  D: 'Uncomfortable',
  E: 'Dangerous',
  F: 'CRITICAL',
};

function TrendIcon({ trend }: { trend: string }) {
  if (trend === 'increasing') return <TrendingUp size={14} className="text-red-400" />;
  if (trend === 'decreasing') return <TrendingDown size={14} className="text-green-400" />;
  return <Minus size={14} className="text-slate-400" />;
}

function ZoneCard({ zone, selected, onClick }: {
  zone: ZoneDensity;
  selected: boolean;
  onClick: () => void;
}) {
  const color = FRUIN_COLORS[zone.fruin_level] ?? '#64748b';
  const pct = Math.round((zone.people_count / zone.capacity) * 100);
  const isCritical = ['D', 'E', 'F'].includes(zone.fruin_level);

  return (
    <motion.button
      layout
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className={`
        relative flex flex-col gap-1 rounded-xl p-3 text-left transition-all
        border cursor-pointer w-full
        ${selected ? 'border-blue-500 bg-blue-950/60' : 'border-white/10 bg-white/5 hover:bg-white/10'}
        ${isCritical ? 'animate-pulse-slow' : ''}
      `}
      aria-label={`Zone ${zone.zone_name}, density ${zone.fruin_level}`}
    >
      {/* Density indicator strip */}
      <div
        className="absolute top-0 left-0 h-1 rounded-t-xl transition-all duration-500"
        style={{ width: `${pct}%`, backgroundColor: color }}
      />

      <div className="flex items-center justify-between mt-1">
        <span className="text-xs font-medium text-slate-300 truncate">{zone.zone_name}</span>
        <TrendIcon trend={zone.trend} />
      </div>

      <div className="flex items-center gap-2">
        <span
          className="text-xs font-bold px-1.5 py-0.5 rounded"
          style={{ backgroundColor: color + '33', color }}
        >
          {zone.fruin_level}
        </span>
        <span className="text-[11px] text-slate-400">{FRUIN_LABELS[zone.fruin_level]}</span>
      </div>

      <div className="flex items-center gap-1 text-[11px] text-slate-500">
        <Users size={10} />
        <span>{zone.people_count.toLocaleString()} / {zone.capacity.toLocaleString()}</span>
      </div>

      <div
        className="h-1 rounded-full bg-white/10 mt-1"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="h-1 rounded-full transition-all duration-700"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
    </motion.button>
  );
}

function StadiumMapVisual({ zones, selectedZone, onZoneClick }: {
  zones: ZoneDensity[];
  selectedZone: string | null;
  onZoneClick: (id: string) => void;
}) {
  // SVG-based stadium diagram (fallback when Google Maps is not loaded)
  const gridCols = 4;
  const gridRows = Math.ceil(zones.length / gridCols);

  return (
    <div className="relative w-full rounded-2xl overflow-hidden bg-slate-900 border border-white/10"
         style={{ minHeight: 360 }}>
      {/* Stadium outline */}
      <div className="absolute inset-4 rounded-[40%] border-2 border-slate-700 flex items-center justify-center">
        <div className="text-slate-600 text-xs font-mono">PITCH</div>
      </div>

      {/* Zone grid overlay */}
      <div
        className="absolute inset-0 grid gap-1 p-2"
        style={{ gridTemplateColumns: `repeat(${gridCols}, 1fr)`, gridTemplateRows: `repeat(${gridRows}, 1fr)` }}
      >
        {zones.map((zone) => {
          const color = FRUIN_COLORS[zone.fruin_level] ?? '#64748b';
          const isSelected = selectedZone === zone.zone_id;
          return (
            <motion.button
              key={zone.zone_id}
              initial={{ opacity: 0 }}
              animate={{ opacity: 0.75 }}
              whileHover={{ opacity: 1, scale: 1.05 }}
              onClick={() => onZoneClick(zone.zone_id)}
              className={`rounded-lg cursor-pointer transition-all ${isSelected ? 'ring-2 ring-white' : ''}`}
              style={{ backgroundColor: color }}
              title={`${zone.zone_name}: Level ${zone.fruin_level} — ${zone.people_count} people`}
              aria-label={`${zone.zone_name}, Fruin level ${zone.fruin_level}`}
            />
          );
        })}
      </div>

      {/* Legend */}
      <div className="absolute bottom-3 right-3 flex flex-col gap-1 bg-slate-900/80 rounded-lg p-2 backdrop-blur-sm">
        {Object.entries(FRUIN_COLORS).map(([level, color]) => (
          <div key={level} className="flex items-center gap-1.5">
            <div className="w-3 h-3 rounded-sm" style={{ backgroundColor: color }} />
            <span className="text-[10px] text-slate-400">{level} – {FRUIN_LABELS[level]}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function CrowdHeatmap() {
  const { zones, selectedZone, setSelectedZone } = useStore();
  const { isLoading, error } = useHeatmapPolling();

  const hotspots = zones.filter(z => ['D', 'E', 'F'].includes(z.fruin_level));
  const totalPeople = zones.reduce((s, z) => s + z.people_count, 0);
  const totalCapacity = zones.reduce((s, z) => s + z.capacity, 0);
  const occupancyPct = totalCapacity > 0 ? Math.round((totalPeople / totalCapacity) * 100) : 0;

  if (isLoading && zones.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-500 text-sm">
        Loading heatmap data…
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4 h-full">
      {/* Summary bar */}
      <div className="grid grid-cols-3 gap-3">
        <div className="rounded-xl bg-white/5 border border-white/10 p-3 flex flex-col gap-1">
          <span className="text-[11px] text-slate-400 uppercase tracking-wide">Attendance</span>
          <span className="text-2xl font-bold text-white">{totalPeople.toLocaleString()}</span>
          <span className="text-xs text-slate-500">{occupancyPct}% capacity</span>
        </div>
        <div className={`rounded-xl border p-3 flex flex-col gap-1 ${
          hotspots.length > 0 ? 'bg-orange-950/40 border-orange-500/40' : 'bg-white/5 border-white/10'
        }`}>
          <span className="text-[11px] text-slate-400 uppercase tracking-wide">Hotspots</span>
          <span className={`text-2xl font-bold ${hotspots.length > 0 ? 'text-orange-400' : 'text-white'}`}>
            {hotspots.length}
          </span>
          <span className="text-xs text-slate-500">Zones Level D+</span>
        </div>
        <div className="rounded-xl bg-white/5 border border-white/10 p-3 flex flex-col gap-1">
          <span className="text-[11px] text-slate-400 uppercase tracking-wide">Zones</span>
          <span className="text-2xl font-bold text-white">{zones.length}</span>
          <span className="text-xs text-slate-500">Monitored</span>
        </div>
      </div>

      {/* Alert banner for critical zones */}
      <AnimatePresence>
        {hotspots.filter(z => z.fruin_level === 'F').map(zone => (
          <motion.div
            key={zone.zone_id}
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            className="flex items-center gap-2 bg-red-950/60 border border-red-500/50 rounded-xl px-4 py-2"
            role="alert"
          >
            <AlertTriangle size={16} className="text-red-400 shrink-0" />
            <span className="text-sm text-red-200">
              <strong>{zone.zone_name}</strong> at CRITICAL density ({zone.density_per_sqm.toFixed(2)} p/m²).
              Evacuation protocol may be required.
            </span>
          </motion.div>
        ))}
      </AnimatePresence>

      {/* Stadium map */}
      <StadiumMapVisual
        zones={zones}
        selectedZone={selectedZone}
        onZoneClick={(id) => setSelectedZone(selectedZone === id ? null : id)}
      />

      {/* Zone list */}
      <div className="grid grid-cols-2 gap-2 max-h-80 overflow-y-auto pr-1">
        {zones.map(zone => (
          <ZoneCard
            key={zone.zone_id}
            zone={zone}
            selected={selectedZone === zone.zone_id}
            onClick={() => setSelectedZone(selectedZone === zone.zone_id ? null : zone.zone_id)}
          />
        ))}
      </div>
    </div>
  );
}
