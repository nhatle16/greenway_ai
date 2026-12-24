import React, { useEffect, useState } from 'react';
import { ArrowUpDown, Loader2 } from 'lucide-react';
import { MODES, formatMinutes, placeName, type ThreadState, type TripOption } from '../lib/trip';
import { OptionList } from './OptionList';
import { RouteMap } from './RouteMap';
import { TripInfo } from './TripInfo';
import { SERVER_DOWN } from '../lib/serverDown';

type Point = { lat: number; lng: number; name: string };
type Shown = { from: Point; to: Point; options: TripOption[] };

interface MapViewProps {
  state: ThreadState | null;
  chatOpen: boolean;
  onRouteChange: (route: string | null) => void;
}

/** The conversation's trip, if it has map data. */
function fromTrip(trip?: ThreadState['active_trip']): Shown | null {
  const a = trip?.origin, b = trip?.destination;
  if (a?.lat == null || a.lng == null || b?.lat == null || b.lng == null || !trip?.options?.length) return null;
  return {
    from: { lat: a.lat, lng: a.lng, name: placeName(a) },
    to: { lat: b.lat, lng: b.lng, name: placeName(b) },
    options: trip.options,
  };
}

/** The landing page: search two places or ask the chatbot, compare the options, see them on the map. */
export const MapView: React.FC<MapViewProps> = ({ state, chatOpen, onRouteChange }) => {
  const trip = state?.active_trip;
  // null until edited, so the fields follow the chat's trip, which can load after this opens
  const [originText, setOrigin] = useState<string | null>(null);
  const [destinationText, setDestination] = useState<string | null>(null);
  const origin = originText ?? trip?.origin?.city ?? '';
  const destination = destinationText ?? trip?.destination?.city ?? '';
  const [result, setResult] = useState<Shown | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [picked, setPicked] = useState<string | null>(null);

  // A new comparison from the chatbot takes over from an earlier search here
  const chatTrip = fromTrip(trip);
  const chatTripKey = chatTrip && JSON.stringify([chatTrip.from, chatTrip.to, trip?.comparison_id]);
  const [seenTripKey, setSeenTripKey] = useState<string | null>(null);
  if (chatTripKey && chatTripKey !== seenTripKey) {
    setSeenTripKey(chatTripKey);
    setOrigin(null);
    setDestination(null);
    setResult(null);
    setPicked(null);
    setError(null);
  }

  const shown = result ?? chatTrip;
  const route = shown && `from ${shown.from.name} to ${shown.to.name}`;
  useEffect(() => onRouteChange(route)); // cheap: it only writes a ref
  const options = shown?.options ?? [];
  const selected = options.some(o => o.mode === picked) ? picked! : options[0]?.mode;

  async function search(e: React.FormEvent) {
    e.preventDefault();
    // Keep the fields on what was searched, even if the chat's trip changes later
    setOrigin(origin);
    setDestination(destination);
    setLoading(true);
    setError(null);
    try {
      const r = await fetch(`/api/routes/compare?${new URLSearchParams({ origin, destination })}`).catch(() => null);
      // No JSON means the backend is down or crashed: the proxy's 502 and the server's 500 aren't JSON
      const body = await r?.json().catch(() => null);
      if (!r || !body) throw new Error(SERVER_DOWN);
      if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Enter both places.');
      setResult({
        from: { ...body.origin_point, name: body.origin },
        to: { ...body.destination_point, name: body.destination },
        options: body.options,
      });
      setPicked(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not compare routes.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="map-view">
      <aside className="map-view-side" aria-label="Directions">
        <h2 className="trip-title">Directions</h2>

        <form className="map-form" onSubmit={search}>
          <div className="map-fields">
            <label className="map-field">From
              <input value={origin} onChange={e => setOrigin(e.target.value)} placeholder="e.g. Saskatoon" required maxLength={200} />
            </label>
            <label className="map-field">To
              <input value={destination} onChange={e => setDestination(e.target.value)} placeholder="e.g. Regina" required maxLength={200} />
            </label>
          </div>
          <button
            type="button"
            className="icon-btn map-swap"
            aria-label="Swap start and destination"
            onClick={() => { setOrigin(destination); setDestination(origin); }}
          >
            <ArrowUpDown size={16} />
          </button>
          <button type="submit" className="map-submit" disabled={loading}>
            {loading ? <><Loader2 size={15} className="spin" /> Comparing…</> : 'Compare routes'}
          </button>
        </form>

        {error && <p className="map-error" role="alert">{error}</p>}

        <section className="trip-section" aria-live="polite">
          <h3 className="trip-heading">Ways to get there</h3>
          {options.length === 0 ? (
            <p className="trip-muted">Enter two places, or ask the chatbot, to compare routes by CO₂.</p>
          ) : (
            <OptionList options={options} selected={selected} onSelect={setPicked} />
          )}
        </section>
        {options.length > 0 && (
          <p className="trip-muted">
            {!result && trip?.total_carbon_emission_kg != null && (
              <>Your choice: {MODES[trip.chosen_mode ?? '']?.label ?? trip.chosen_mode}, {trip.total_carbon_emission_kg} kg CO₂. </>
            )}
            Emissions are per traveller for the whole route. Click a route on the map for details.
          </p>
        )}
        <TripInfo state={state} />
      </aside>

      <div className="map-view-map">
        <RouteMap
          chatOpen={chatOpen}
          origin={shown?.from}
          destination={shown?.to}
          options={options.map(o => ({
            mode: o.mode,
            label: MODES[o.mode]?.label ?? o.mode,
            color: MODES[o.mode]?.color ?? '#10b981',
            time: formatMinutes(o.duration_minutes),
            co2_kg: o.co2_kg,
            polyline: o.polyline,
          }))}
          selected={selected}
          onSelect={setPicked}
        />
      </div>
    </div>
  );
};
