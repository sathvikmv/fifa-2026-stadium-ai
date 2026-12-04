/**
 * StadiumIQ — Main Command Center Layout
 * Futuristic dark-glass dashboard with live heatmap, AI copilot,
 * alerts panel, incidents, sustainability, and parking.
 */
import { useState } from 'react';
import { motion } from 'framer-motion';
import { Toaster } from 'react-hot-toast';
import {
  LayoutDashboard, Map, AlertTriangle, Activity,
  Zap, Car, Bot, Menu, Shield, ChevronLeft, Globe,
} from 'lucide-react';

import { MetricsBar } from './MetricsBar';
import { CrowdHeatmap } from '../heatmap/CrowdHeatmap';
import { AlertPanel } from '../alerts/AlertPanel';
import { AICopilot } from '../copilot/AICopilot';
import { IncidentTable } from './IncidentTable';
import { SustainabilityPanel } from './SustainabilityPanel';
import { ParkingPanel } from './ParkingPanel';
import { useStore } from '../../store/useStore';
import { useIncidentsPolling } from '../../hooks/usePolling';

const TABS = [
  { id: 'heatmap',        label: 'Heatmap',       icon: Map },
  { id: 'incidents',      label: 'Incidents',     icon: Activity },
  { id: 'sustainability', label: 'Sustainability', icon: Zap },
  { id: 'parking',        label: 'Parking',       icon: Car },
  { id: 'security',       label: 'Security',      icon: Shield },
] as const;

const VENUES = [
  { id: 'demo_stadium',      label: 'Demo Stadium (Dev)' },
  { id: 'dallas_att',        label: 'Dallas — AT&T Stadium' },
  { id: 'new_york_metlife',  label: 'New York — MetLife' },
  { id: 'los_angeles_sofi',  label: 'Los Angeles — SoFi' },
  { id: 'atlanta_mercedes_benz', label: 'Atlanta — Mercedes-Benz' },
];

function Sidebar({ open, toggle }: { open: boolean; toggle: () => void }) {
  const { activeTab, setActiveTab, alerts } = useStore();
  const criticalCount = alerts.filter(a => !a.acknowledged && ['CRITICAL', 'EMERGENCY'].includes(a.severity)).length;

  return (
    <motion.aside
      animate={{ width: open ? 220 : 64 }}
      className="flex flex-col h-full bg-slate-950 border-r border-white/10 shrink-0 overflow-hidden"
      aria-label="Navigation sidebar"
    >
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 py-5 border-b border-white/10">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-600 to-blue-600 flex items-center justify-center shrink-0">
          <LayoutDashboard size={16} className="text-white" aria-hidden="true" />
        </div>
        {open && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <div className="text-sm font-bold text-white">StadiumIQ</div>
            <div className="text-[10px] text-slate-500">Command Center</div>
          </motion.div>
        )}
      </div>

      {/* Nav tabs */}
      <nav className="flex flex-col gap-1 p-2 flex-1" aria-label="Main navigation">
        {TABS.map(tab => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`
                flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition-all relative
                ${isActive
                  ? 'bg-violet-600/30 text-violet-300 border border-violet-500/30'
                  : 'text-slate-400 hover:text-white hover:bg-white/8'
                }
              `}
              aria-current={isActive ? 'page' : undefined}
              title={!open ? tab.label : undefined}
            >
              <Icon size={16} className="shrink-0" aria-hidden="true" />
              {open && <span className="truncate">{tab.label}</span>}
              {tab.id === 'incidents' && criticalCount > 0 && (
                <span className="absolute top-1 right-1 w-4 h-4 bg-red-500 rounded-full text-[9px] text-white flex items-center justify-center font-bold">
                  {criticalCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Collapse button */}
      <button
        onClick={toggle}
        className="flex items-center justify-center py-4 text-slate-500 hover:text-white transition-colors border-t border-white/10"
        aria-label={open ? 'Collapse sidebar' : 'Expand sidebar'}
      >
        <ChevronLeft size={16} className={`transition-transform ${open ? '' : 'rotate-180'}`} aria-hidden="true" />
      </button>
    </motion.aside>
  );
}

function TabContent() {
  const { activeTab } = useStore();
  useIncidentsPolling();

  return (
    <motion.div
      key={activeTab}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex-1 overflow-y-auto"
    >
      {activeTab === 'heatmap'        && <CrowdHeatmap />}
      {activeTab === 'incidents'      && <IncidentTable />}
      {activeTab === 'sustainability' && <SustainabilityPanel />}
      {activeTab === 'parking'        && <ParkingPanel />}
      {activeTab === 'security'       && (
        <div className="flex items-center justify-center h-64 text-slate-500 text-sm">
          Security dashboard — integration with CCTV feeds and threat scoring
        </div>
      )}
    </motion.div>
  );
}

export function CommandCenter() {
  const { venueId, setVenueId, sidebarOpen, toggleSidebar, alerts } = useStore();
  const unackedCritical = alerts.filter(a => !a.acknowledged && a.severity === 'EMERGENCY').length;

  return (
    <div
      className="flex h-screen bg-[#080b14] text-white font-sans overflow-hidden"
      style={{ fontFamily: "'Inter', sans-serif" }}
    >
      <Toaster
        position="top-right"
        toastOptions={{
          style: { background: '#1e293b', color: '#f1f5f9', border: '1px solid rgba(255,255,255,0.1)' },
        }}
      />

      {/* Sidebar */}
      <Sidebar open={sidebarOpen} toggle={toggleSidebar} />

      {/* Main area */}
      <div className="flex flex-col flex-1 overflow-hidden">

        {/* Top bar */}
        <header className="flex items-center gap-4 px-6 py-3 border-b border-white/10 bg-slate-950/60 backdrop-blur-sm shrink-0">
          <button
            onClick={toggleSidebar}
            className="text-slate-400 hover:text-white transition-colors"
            aria-label="Toggle sidebar"
          >
            <Menu size={18} aria-hidden="true" />
          </button>

          {/* Emergency banner */}
          {unackedCritical > 0 && (
            <motion.div
              animate={{ opacity: [1, 0.6, 1] }}
              transition={{ duration: 1.2, repeat: Infinity }}
              className="flex items-center gap-2 bg-red-900/50 border border-red-500/50 rounded-lg px-3 py-1.5"
              role="alert"
              aria-live="assertive"
            >
              <AlertTriangle size={14} className="text-red-400" aria-hidden="true" />
              <span className="text-xs text-red-200 font-semibold">
                {unackedCritical} EMERGENCY ALERT{unackedCritical > 1 ? 'S' : ''}
              </span>
            </motion.div>
          )}

          <div className="ml-auto flex items-center gap-3">
            {/* Venue selector */}
            <div className="flex items-center gap-2">
              <Globe size={14} className="text-slate-400" aria-hidden="true" />
              <select
                value={venueId}
                onChange={e => setVenueId(e.target.value)}
                className="bg-white/8 border border-white/15 text-sm text-white rounded-lg px-3 py-1.5 focus:outline-none focus:border-violet-500/60"
                aria-label="Select venue"
              >
                {VENUES.map(v => (
                  <option key={v.id} value={v.id} style={{ background: '#1e293b' }}>
                    {v.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-1.5 text-[11px]">
              <div className="w-2 h-2 rounded-full bg-green-400 animate-pulse" aria-hidden="true" />
              <span className="text-green-400 font-medium">Live</span>
            </div>
          </div>
        </header>

        {/* Content */}
        <div className="flex flex-1 overflow-hidden gap-0">

          {/* Centre — Metrics + Tab content */}
          <div className="flex flex-col flex-1 overflow-hidden p-4 gap-4">
            {/* Live metrics bar */}
            <MetricsBar />

            {/* Tab content */}
            <TabContent />
          </div>

          {/* Right panel — Alerts + AI Copilot */}
          <div className="w-[360px] shrink-0 flex flex-col border-l border-white/10 bg-slate-950/50 overflow-hidden">
            {/* Alerts — top half */}
            <div className="flex-1 overflow-hidden p-4 border-b border-white/10">
              <AlertPanel />
            </div>

            {/* AI Copilot — bottom half */}
            <div className="h-[400px] p-4 flex flex-col">
              <AICopilot />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
