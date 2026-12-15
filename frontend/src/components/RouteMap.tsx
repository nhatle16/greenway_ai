import React, { useEffect } from 'react';
import { CircleMarker, MapContainer, Polyline, Popup, ScaleControl, TileLayer, Tooltip, useMap } from 'react-leaflet';
import type { LatLngTuple } from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { decodePolyline } from '../lib/polyline';

export interface MapOption {
  mode: string;
  label: string;
  color: string;
  time: string;
  co2_kg: number;
  polyline?: string | null;
}

interface RouteMapProps {
  origin: { lat: number; lng: number; name: string };
  destination: { lat: number; lng: number; name: string };
  options: MapOption[];
  selected: string;
  onSelect: (mode: string) => void;
  className?: string;
}

/** Keeps the whole trip in view when the trip changes or the map's box resizes. */
function FitTo({ points }: { points: LatLngTuple[] }) {
  const map = useMap();
  const key = points.map(p => p.join(',')).join(';');
  useEffect(() => {
    // The panel is display:none on narrow screens, so Leaflet must re-measure once it shows
    const fit = () => {
      map.invalidateSize();
      if (map.getSize().x > 0) map.fitBounds(points, { padding: [24, 24] });
    };
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map, key]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

/** Map of the active trip: the chosen mode's route in colour, the others in grey. */
export const RouteMap: React.FC<RouteMapProps> = ({ origin, destination, options, selected, onSelect, className = 'route-map' }) => {
  const a: LatLngTuple = [origin.lat, origin.lng];
  const b: LatLngTuple = [destination.lat, destination.lng];
  // A flight, or a route the API gave no line for, is drawn as a straight line
  const lines = options.map(o => ({ ...o, points: o.polyline ? decodePolyline(o.polyline) : [a, b] }));
  const chosen = lines.find(l => l.mode === selected);
  const others = lines.filter(l => l.mode !== selected);

  return (
    <MapContainer className={className} center={a} zoom={10} scrollWheelZoom={false}>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ScaleControl position="bottomleft" imperial={false} />
      <FitTo points={[a, b, ...(chosen?.points ?? [])]} />

      {others.map(l => (
        <Polyline
          key={l.mode}
          positions={l.points}
          pathOptions={{ color: '#7b8590', weight: 4, opacity: 0.7, dashArray: '2 8' }}
          eventHandlers={{ click: () => onSelect(l.mode) }}
        >
          <Tooltip sticky>{l.label}</Tooltip>
        </Polyline>
      ))}

      {chosen && (
        <>
          <Polyline positions={chosen.points} pathOptions={{ color: '#ffffff', weight: 9, opacity: 0.9 }} />
          <Polyline
            positions={chosen.points}
            pathOptions={{ color: chosen.color, weight: 5, dashArray: chosen.mode === 'flight' ? '8 8' : undefined }}
          >
            <Popup>
              <strong>{chosen.label}</strong>
              <br />Travel time: {chosen.time}
              <br />Carbon: {chosen.co2_kg} kg CO₂
            </Popup>
          </Polyline>
        </>
      )}

      <CircleMarker center={a} radius={7} pathOptions={{ color: '#1b1f23', weight: 3, fillColor: '#ffffff', fillOpacity: 1 }}>
        <Tooltip permanent direction="right">{origin.name}</Tooltip>
      </CircleMarker>
      <CircleMarker center={b} radius={7} pathOptions={{ color: '#ffffff', weight: 3, fillColor: '#1b1f23', fillOpacity: 1 }}>
        <Tooltip permanent direction="right">{destination.name}</Tooltip>
      </CircleMarker>
    </MapContainer>
  );
};
