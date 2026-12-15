import React, { useState } from 'react';
import { CloudSun } from 'lucide-react';
import { MODES, placeName, type ThreadState } from '../lib/trip';
import { OptionList } from './OptionList';

interface TripPanelProps {
  state: ThreadState | null;
}

/** Right-hand panel: travel options compared by CO₂, weather, preferences and remembered facts. */
export const TripPanel: React.FC<TripPanelProps> = ({ state }) => {
  const [picked, setPicked] = useState<string | null>(null);

  const trip = state?.active_trip;
  // Already sorted greenest first by the backend
  const options = trip?.options ?? [];
  // The greenest option is highlighted until the user picks another
  const selected = options.some(o => o.mode === picked) ? picked! : options[0]?.mode;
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
          <span className="trip-muted">{trip.total_carbon_emission_kg} kg CO₂ by {MODES[trip.chosen_mode ?? '']?.label.toLowerCase() ?? trip.chosen_mode}</span>
        )}
      </section>

      <section className="trip-section">
        <h3 className="trip-heading">Options by CO₂</h3>
        {options.length === 0 ? (
          <p className="trip-muted">Ask how to get from one place to another to compare options here.</p>
        ) : (
          <OptionList options={options} selected={selected} onSelect={setPicked} />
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
