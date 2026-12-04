/**
 * StadiumIQ Command Center — Global State (Zustand)
 */
import { create } from 'zustand';

export type AlertSeverity = 'INFO' | 'WARNING' | 'HIGH' | 'CRITICAL' | 'EMERGENCY';
export type IncidentStatus = 'OPEN' | 'RESPONDING' | 'RESOLVED' | 'CLOSED';

export interface ZoneDensity {
  zone_id: string;
  zone_name: string;
  density_per_sqm: number;
  fruin_level: 'A' | 'B' | 'C' | 'D' | 'E' | 'F';
  people_count: number;
  capacity: number;
  trend: 'increasing' | 'decreasing' | 'stable';
  lat: number;
  lng: number;
  width_m: number;
  height_m: number;
}

export interface ActiveAlert {
  alert_id: string;
  venue_id: string;
  severity: AlertSeverity;
  alert_type: string;
  title: string;
  message: string;
  zone_id?: string;
  created_at: string;
  acknowledged: boolean;
}

export interface Incident {
  incident_id: string;
  venue_id: string;
  incident_type: string;
  status: IncidentStatus;
  severity: AlertSeverity;
  location_description: string;
  description: string;
  created_at: string;
  updated_at: string;
  ai_summary?: string;
}

export interface MatchInfo {
  match_id: string;
  home_team: string;
  away_team: string;
  home_score: number;
  away_score: number;
  status: string;
  minute?: number;
  attendance?: number;
}

export interface ParkingLot {
  lot_id: string;
  lot_name: string;
  total_spaces: number;
  available_spaces: number;
  occupancy_pct: number;
  walking_minutes_to_gate: number;
  lat: number;
  lng: number;
}

export interface SustainabilityData {
  energy_consumption_mwh: number;
  solar_generation_kwh: number;
  renewable_pct: number;
  total_carbon_tco2e: number;
  recycling_rate_pct: number;
  sustainability_score: number;
  water_consumption_liters: number;
}

export interface CopilotMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  sources?: string[];
}

interface CommandCenterState {
  // Config
  venueId: string;
  setVenueId: (id: string) => void;

  // Data
  zones: ZoneDensity[];
  setZones: (zones: ZoneDensity[]) => void;

  alerts: ActiveAlert[];
  setAlerts: (alerts: ActiveAlert[]) => void;
  acknowledgeAlert: (alertId: string) => void;

  incidents: Incident[];
  setIncidents: (incidents: Incident[]) => void;

  match: MatchInfo | null;
  setMatch: (match: MatchInfo) => void;

  parking: ParkingLot[];
  setParking: (lots: ParkingLot[]) => void;

  sustainability: SustainabilityData | null;
  setSustainability: (data: SustainabilityData) => void;

  // AI Copilot
  copilotMessages: CopilotMessage[];
  addCopilotMessage: (msg: CopilotMessage) => void;
  copilotSessionId: string | null;
  setCopilotSessionId: (id: string) => void;
  copilotLoading: boolean;
  setCopilotLoading: (v: boolean) => void;

  // UI state
  selectedZone: string | null;
  setSelectedZone: (id: string | null) => void;
  sidebarOpen: boolean;
  toggleSidebar: () => void;
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

export const useStore = create<CommandCenterState>((set) => ({
  venueId: 'demo_stadium',
  setVenueId: (id) => set({ venueId: id }),

  zones: [],
  setZones: (zones) => set({ zones }),

  alerts: [],
  setAlerts: (alerts) => set({ alerts }),
  acknowledgeAlert: (alertId) =>
    set((s) => ({
      alerts: s.alerts.map((a) =>
        a.alert_id === alertId ? { ...a, acknowledged: true } : a
      ),
    })),

  incidents: [],
  setIncidents: (incidents) => set({ incidents }),

  match: null,
  setMatch: (match) => set({ match }),

  parking: [],
  setParking: (parking) => set({ parking }),

  sustainability: null,
  setSustainability: (sustainability) => set({ sustainability }),

  copilotMessages: [
    {
      id: '0',
      role: 'assistant',
      content:
        'StadiumIQ AI Copilot online. I have full visibility into venue operations. Ask me anything — crowd status, incident summaries, energy metrics, or generate an executive brief.',
      timestamp: new Date(),
    },
  ],
  addCopilotMessage: (msg) =>
    set((s) => ({ copilotMessages: [...s.copilotMessages, msg] })),
  copilotSessionId: null,
  setCopilotSessionId: (id) => set({ copilotSessionId: id }),
  copilotLoading: false,
  setCopilotLoading: (v) => set({ copilotLoading: v }),

  selectedZone: null,
  setSelectedZone: (id) => set({ selectedZone: id }),
  sidebarOpen: true,
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  activeTab: 'heatmap',
  setActiveTab: (tab) => set({ activeTab: tab }),
}));
