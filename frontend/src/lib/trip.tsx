import React from 'react';
import { Bike, Bus, Car, Footprints, Plane, Route } from 'lucide-react';

export interface Place { city?: string | null; country?: string | null; lat?: number; lng?: number }

/** One row from the route comparison (the agent's tool or /api/routes/compare). */
export interface TripOption {
  mode: string;
  distance_km: number;
  duration_minutes: number | null;
  co2_kg: number;
  saving_vs_driving_kg: number | null;
  polyline?: string | null;
}

export interface ThreadState {
  user_location: Place | null;
  preferences: Record<string, string | number | boolean | null> | null;
  active_trip: {
    origin?: Place | null;
    destination?: Place | null;
    options?: TripOption[] | null;
    comparison_id?: string | null;
    chosen_mode?: string | null;
    total_carbon_emission_kg?: number | null;
  } | null;
  weather_context: { location_name?: string | null; temperature?: number | null; condition?: string | null; wind_speed?: number | null; is_outdoor_friendly?: boolean | null } | null;
  facts: Record<string, string>;
}

// Colours differ in lightness too, so routes stay apart for colour-blind users
export const MODES: Record<string, { label: string; icon: React.ReactNode; color?: string }> = {
  walking: { label: 'Walking', icon: <Footprints size={15} /> },
  bicycling: { label: 'Cycling', icon: <Bike size={15} />, color: '#1e8a4c' },
  transit: { label: 'Public transit', icon: <Bus size={15} />, color: '#c2560c' },
  motorcycle: { label: 'Motorbike', icon: <Route size={15} /> },
  driving: { label: 'Car', icon: <Car size={15} />, color: '#1a6edb' },
  flight: { label: 'Flight', icon: <Plane size={15} />, color: '#6b4fd8' },
};

export const placeName = (p?: Place | null) => p?.city || p?.country || '?';

export function formatMinutes(min: number | null) {
  if (min == null) return '—';
  const h = Math.floor(min / 60);
  return h ? `${h} h ${min % 60} m` : `${min} m`;
}
