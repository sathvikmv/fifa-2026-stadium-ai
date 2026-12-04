/**
 * StadiumIQ Command Center — API Client
 * Centralised axios instance with auth, retry, and error handling.
 */
import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios';

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8080';

export const apiClient = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  timeout: 15_000,
  headers: { 'Content-Type': 'application/json' },
});

// Attach operator auth token on every request
apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem('stadiumiq_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Normalise error responses
apiClient.interceptors.response.use(
  (res) => res,
  (error: AxiosError<{ error: string; detail?: string }>) => {
    const msg = error.response?.data?.detail ?? error.response?.data?.error ?? error.message;
    return Promise.reject(new Error(msg));
  }
);

// ── Typed API helpers ──────────────────────────────────────────────────────────

export const api = {
  // Crowd
  getHeatmap: (venueId: string) =>
    apiClient.get(`/crowd/${venueId}/heatmap`).then((r) => r.data),
  getQueues: (venueId: string) =>
    apiClient.get(`/crowd/${venueId}/queues`).then((r) => r.data),

  // Incidents
  getIncidents: (venueId: string) =>
    apiClient.get(`/incidents/${venueId}`).then((r) => r.data),
  createIncident: (body: object) =>
    apiClient.post('/incidents', body).then((r) => r.data),
  updateIncident: (venueId: string, id: string, body: object) =>
    apiClient.patch(`/incidents/${venueId}/${id}`, body).then((r) => r.data),

  // Alerts
  getAlerts: (venueId: string) =>
    apiClient.get(`/alerts/${venueId}`).then((r) => r.data),
  acknowledgeAlert: (venueId: string, alertId: string, by: string) =>
    apiClient.patch(`/alerts/${venueId}/${alertId}/acknowledge`, { acknowledged_by: by }).then((r) => r.data),

  // Match & Weather
  getCurrentMatch: (venueId: string) =>
    apiClient.get(`/match/${venueId}/current`).then((r) => r.data),
  getWeather: (venueId: string) =>
    apiClient.get(`/match/${venueId}/weather`).then((r) => r.data),

  // Parking
  getParking: (venueId: string) =>
    apiClient.get(`/parking/${venueId}`).then((r) => r.data),

  // Sustainability
  getSustainability: (venueId: string) =>
    apiClient.get(`/sustainability/${venueId}/snapshot`).then((r) => r.data),

  // Operations
  getOperationsStatus: (venueId: string) =>
    apiClient.get(`/operations/${venueId}/status`).then((r) => r.data),
  getExecutiveBrief: (venueId: string) =>
    apiClient.get(`/operations/${venueId}/brief`).then((r) => r.data),
  generateBrief: (venueId: string) =>
    apiClient.post(`/operations/${venueId}/brief/generate`).then((r) => r.data),

  // Chat (Copilot)
  sendChat: (body: { message: string; session_id?: string; venue_id: string }) =>
    apiClient.post('/chat', body).then((r) => r.data),
};
