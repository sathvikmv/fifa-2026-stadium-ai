/**
 * StadiumIQ — Polling hooks for live data refresh.
 * Uses react-query with configurable refetch intervals.
 */
import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { api } from '../api/client';
import { useStore } from '../store/useStore';

export function useHeatmapPolling() {
  const { venueId, setZones } = useStore();
  const query = useQuery({
    queryKey: ['heatmap', venueId],
    queryFn: () => api.getHeatmap(venueId),
    refetchInterval: 30_000, // every 30 seconds
    staleTime: 25_000,
  });

  useEffect(() => {
    if (query.data?.zones) setZones(query.data.zones);
  }, [query.data, setZones]);

  return query;
}

export function useAlertsPolling() {
  const { venueId, setAlerts } = useStore();
  const query = useQuery({
    queryKey: ['alerts', venueId],
    queryFn: () => api.getAlerts(venueId),
    refetchInterval: 15_000,
    staleTime: 10_000,
  });

  useEffect(() => {
    if (query.data) setAlerts(query.data);
  }, [query.data, setAlerts]);

  return query;
}

export function useIncidentsPolling() {
  const { venueId, setIncidents } = useStore();
  const query = useQuery({
    queryKey: ['incidents', venueId],
    queryFn: () => api.getIncidents(venueId),
    refetchInterval: 20_000,
    staleTime: 15_000,
  });

  useEffect(() => {
    if (query.data) setIncidents(query.data);
  }, [query.data, setIncidents]);

  return query;
}

export function useMatchPolling() {
  const { venueId, setMatch } = useStore();
  const query = useQuery({
    queryKey: ['match', venueId],
    queryFn: () => api.getCurrentMatch(venueId),
    refetchInterval: 15_000,
    staleTime: 10_000,
  });

  useEffect(() => {
    if (query.data) setMatch(query.data);
  }, [query.data, setMatch]);

  return query;
}

export function useParkingPolling() {
  const { venueId, setParking } = useStore();
  const query = useQuery({
    queryKey: ['parking', venueId],
    queryFn: () => api.getParking(venueId),
    refetchInterval: 60_000,
    staleTime: 55_000,
  });

  useEffect(() => {
    if (query.data) setParking(query.data);
  }, [query.data, setParking]);

  return query;
}

export function useSustainabilityPolling() {
  const { venueId, setSustainability } = useStore();
  const query = useQuery({
    queryKey: ['sustainability', venueId],
    queryFn: () => api.getSustainability(venueId),
    refetchInterval: 60_000,
    staleTime: 55_000,
  });

  useEffect(() => {
    if (query.data) setSustainability(query.data);
  }, [query.data, setSustainability]);

  return query;
}
