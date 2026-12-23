import React from 'react';
import { CloudSun } from 'lucide-react';
import type { ThreadState } from '../lib/trip';

/** What the conversation has gathered besides the route: weather, preferences and remembered facts. */
export const TripInfo: React.FC<{ state: ThreadState | null }> = ({ state }) => {
  const weather = state?.weather_context;
  const prefs = Object.entries(state?.preferences ?? {}).filter(([, v]) => v != null && v !== false);
  const facts = Object.entries(state?.facts ?? {});

  return (
    <>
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
    </>
  );
};
