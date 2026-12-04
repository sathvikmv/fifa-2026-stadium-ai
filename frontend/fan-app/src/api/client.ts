/**
 * StadiumIQ Fan App — API client
 */
import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios';

const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8080';

export const apiClient = axios.create({
  baseURL: `${BASE}/api/v1`,
  timeout: 12_000,
  headers: { 'Content-Type': 'application/json' },
});

apiClient.interceptors.request.use((cfg: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem('stadiumiq_fan_token');
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

apiClient.interceptors.response.use(
  r => r,
  (err: AxiosError<{ error: string; detail?: string }>) => {
    const msg = err.response?.data?.detail ?? err.response?.data?.error ?? err.message;
    return Promise.reject(new Error(msg));
  }
);

// ── Typed helpers ──────────────────────────────────────────────────────────────

export const fanApi = {
  // ARIA chat
  chat: (body: { message: string; session_id?: string; venue_id: string; image_url?: string }) =>
    apiClient.post('/chat', body).then(r => r.data as {
      session_id: string; reply: string; sources: string[];
      suggested_actions: string[]; emergency: boolean; latency_ms: number;
    }),

  // Match
  getCurrentMatch: (venueId: string) =>
    apiClient.get(`/match/${venueId}/current`).then(r => r.data),
  getWeather: (venueId: string) =>
    apiClient.get(`/match/${venueId}/weather`).then(r => r.data),
  getSchedule: (params?: { venue_id?: string; team?: string }) =>
    apiClient.get('/match/schedule', { params }).then(r => r.data),

  // Crowd
  getHeatmap: (venueId: string) =>
    apiClient.get(`/crowd/${venueId}/heatmap`).then(r => r.data),
  getQueues: (venueId: string) =>
    apiClient.get(`/crowd/${venueId}/queues`).then(r => r.data),

  // Parking
  getParking: (venueId: string) =>
    apiClient.get(`/parking/${venueId}`).then(r => r.data),
  recommendParking: (venueId: string, section?: string, accessible?: boolean) =>
    apiClient.get(`/parking/${venueId}/recommend`, {
      params: { section, accessible },
    }).then(r => r.data),

  // Navigation
  navigate: (venueId: string, body: { from_location: string; to_location: string; accessibility_required?: boolean }) =>
    apiClient.post(`/navigation/${venueId}`, body).then(r => r.data),

  // Incidents (fan-facing report only)
  reportIncident: (body: object) =>
    apiClient.post('/incidents', body).then(r => r.data),

  // Sustainability (public score)
  getSustainability: (venueId: string) =>
    apiClient.get(`/sustainability/${venueId}/snapshot`).then(r => r.data),
};
