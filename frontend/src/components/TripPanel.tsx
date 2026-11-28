import React, { useEffect, useState } from 'react';
import { Bike, Bus, Car, CloudSun, Footprints, Leaf, Plane, Route } from 'lucide-react';
import type { Message } from '../types/chat';
import { buildTripOptions } from '../lib/tripOptions';

interface Place { city?: string | null; country?: string }

interface ThreadState {
  user_location: Place | null;
  preferences: Record<string, string | number | boolean | null> | null;
  active_trip: { origin?: Place | null; destination?: Place | null; total_carbon_emission_kg?: number | null } | null;
  weather_context: { location_name?: string | null; temperature?: number | null; condition?: string | null; wind_speed?: number | null; is_outdoor_friendly?: boolean | null } | null;
  facts: Record<string, string>;
}

interface TripPanelProps {
  threadId: string | null;
  userId: string;
  messages: Message[];
  isStreaming: boolean;
}

const MODES: Record<string, { label: string; icon: React.ReactNode }> = {
  walking: { label: 'Walking', icon: <Footprints size={15} /> },
  bicycling: { label: 'Cycling', icon: <Bike size={15} /> },
  transit: { label: 'Public transit', icon: <Bus size={15} /> },
  motorcycle: { label: 'Motorbike', icon: <Route size={15} /> },
  driving: { label: 'Car', icon: <Car size={15} /> },
  flight: { label: 'Flight', icon: <Plane size={15} /> },
};

const placeName = (p?: Place | null) => p?.city || p?.country || '?';

function formatMinutes(min: number | null) {
  if (min == null) return '—';
  const h = Math.floor(min / 60);
  return h ? `${h} h ${min % 60} m` : `${min} m`;
}

/** Right-hand panel: travel options compared by CO₂, weather, preferences and remembered facts. */
export const TripPanel: React.FC<TripPanelProps> = ({ threadId, userId, messages, isStreaming }) => {
  const [state, setState] = useState<ThreadState | null>(null);

  // Refetch when switching threads and after each reply finishes
  useEffect(() => {
    if (!threadId || isStreaming) return;
    const ctrl = new AbortController();
    fetch(`/api/threads/${encodeURIComponent(threadId)}/state?user_id=${encodeURIComponent(userId)}`, { signal: ctrl.signal })
      .then(r => (r.ok ? r.json() : null))
      .then(setState)
      .catch(() => {});
    return () => ctrl.abort();
  }, [threadId, userId, isStreaming]);

  const options = buildTripOptions(messages);
  const maxCo2 = Math.max(1, ...options.map(o => o.co2Kg ?? 0));
  const trip = state?.active_trip;
  const weather = state?.weather_context;
  const prefs = Object.entries(state?.preferences ?? {}).filter(([, v]) => v != null && v !== false);
  const facts = Object.entries(state?.facts ?? {});

  return (
    <aside className="trip-panel" aria-label="Trip details">
      <section>
        <span className="trip-label">Active trip</span>
        <h2 className="trip-title">
          {trip?.origin || trip?.destination ? `${placeName(trip.origin)} → ${placeName(trip.destination)}` : 'No trip yet'}
        </h2>
        {trip?.total_carbon_emission_kg != null && (
          <span className="trip-muted">{Math.round(trip.total_carbon_emission_kg)} kg CO₂ total</span>
        )}
      </section>

      <section className="trip-section">
        <h3 className="trip-heading">Options by CO₂</h3>
        {options.length === 0 ? (
          <p className="trip-muted">Ask for a route or flights to compare options here.</p>
        ) : (
          options.map((o, i) => (
            <div key={o.mode} className={`trip-option ${i === 0 && o.co2Kg != null ? 'best' : ''}`}>
              <div className="trip-option-row">
                <span className="trip-option-mode">{MODES[o.mode]?.icon}{MODES[o.mode]?.label ?? o.mode}</span>
                {i === 0 && o.co2Kg != null && <span className="trip-badge"><Leaf size={11} /> Lowest CO₂</span>}
              </div>
              <div className="trip-option-meta">
                <span>{formatMinutes(o.minutes)}</span>
                {o.price && <span>{o.price}</span>}
                <strong>{o.co2Kg != null ? `~${o.co2Kg} kg CO₂` : 'CO₂ unknown'}</strong>
              </div>
              <div className="trip-bar"><div style={{ width: `${((o.co2Kg ?? 0) / maxCo2) * 100}%` }} /></div>
            </div>
          ))
        )}
      </section>

      {weather?.temperature != null && (
        <section className="trip-weather">
          <CloudSun size={28} style={{ color: '#fbbf24', flexShrink: 0 }} aria-hidden="true" />
          <div>
            <div className="trip-weather-title">
              {weather.location_name ?? 'Weather'} · {Math.round(weather.temperature)}° {weather.condition ?? ''}
            </div>
            <div className="trip-muted">
              {weather.wind_speed != null && `Wind ${Math.round(weather.wind_speed)} km/h · `}
              {weather.is_outdoor_friendly ? 'good for biking and walking' : 'not great for biking or walking'}
            </div>
          </div>
        </section>
      )}

      {prefs.length > 0 && (
        <section className="trip-section">
          <h3 className="trip-heading">Your preferences</h3>
          <div className="trip-chips">
            {prefs.map(([k, v]) => (
              <span key={k} className={`trip-chip ${k === 'prioritize_eco' ? 'eco' : ''}`}>
                {k === 'prioritize_eco' ? 'Eco first' : `${k.replace(/_/g, ' ')}: ${v}`}
              </span>
            ))}
          </div>
          <span className="trip-muted">Change these by telling Greenway in the chat.</span>
        </section>
      )}

      {facts.length > 0 && (
        <details className="trip-facts">
          <summary>What Greenway remembers ({facts.length})</summary>
          <ul>{facts.map(([k, v]) => <li key={k}>{k.replace(/_/g, ' ')}: {v}</li>)}</ul>
        </details>
      )}
    </aside>
  );
};
