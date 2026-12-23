import React, { useEffect } from 'react';
import { AttributionControl, CircleMarker, MapContainer, Polyline, Popup, ScaleControl, TileLayer, Tooltip, useMap } from 'react-leaflet';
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

type End = { lat: number; lng: number; name: string };

interface RouteMapProps {
  origin?: End;
  destination?: End;
  options: MapOption[];
  selected: string;
  onSelect: (mode: string) => void;
  chatOpen: boolean;
}

const DEFAULT_CENTER: LatLngTuple = [54, -98]; // Canada, shown before there is a trip
const CHAT_WIDTH = 416; // .chatbot in index.css: 400px plus its 16px margin

/** Keeps the whole trip in view when the trip changes or the map's box resizes. */
function FitTo({ points, chatOpen }: { points: LatLngTuple[]; chatOpen: boolean }) {
  const map = useMap();
  const key = points.map(p => p.join(',')).join(';');
  useEffect(() => {
    const fit = () => {
      map.invalidateSize();
      const width = map.getSize().x;
      // Keep the route clear of the chatbot, unless it covers most of the map anyway
      const right = chatOpen && width > CHAT_WIDTH + 200 ? CHAT_WIDTH : 0;
      if (width === 0) return;
      map.fitBounds(points, {
        paddingTopLeft: [32, 32],
        paddingBottomRight: [right + 90, 32], // 90: room for the place name beside a point
        animate: false, // Leaflet drops a fit requested while an earlier one is still animating
      });
    };
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map, key, chatOpen]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

/** The map; with a trip, the chosen mode's route in colour and the others in grey. */
export const RouteMap: React.FC<RouteMapProps> = ({ origin, destination, options, selected, onSelect, chatOpen }) => {
  const ends: LatLngTuple[] = origin && destination ? [[origin.lat, origin.lng], [destination.lat, destination.lng]] : [];
  // A flight, or a route the API gave no line for, is drawn as a straight line
  const lines = options.map(o => ({ ...o, points: o.polyline ? decodePolyline(o.polyline) : ends }));
  const chosen = lines.find(l => l.mode === selected);
  const others = lines.filter(l => l.mode !== selected);

  return (
    <MapContainer className="route-map" center={DEFAULT_CENTER} zoom={4} attributionControl={false}>
      {/* Bottom left: the chatbot sits bottom right, and OpenStreetMap requires the credit to stay visible */}
      <AttributionControl position="bottomleft" />
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ScaleControl position="bottomleft" imperial={false} />
      {ends.length > 0 && <FitTo points={[...ends, ...(chosen?.points ?? [])]} chatOpen={chatOpen} />}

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

      {origin && destination && (
        <>
          <CircleMarker center={ends[0]} radius={7} pathOptions={{ color: '#1b1f23', weight: 3, fillColor: '#ffffff', fillOpacity: 1 }}>
            <Tooltip permanent direction="right">{origin.name}</Tooltip>
          </CircleMarker>
          <CircleMarker center={ends[1]} radius={7} pathOptions={{ color: '#ffffff', weight: 3, fillColor: '#1b1f23', fillOpacity: 1 }}>
            <Tooltip permanent direction="right">{destination.name}</Tooltip>
          </CircleMarker>
        </>
      )}
    </MapContainer>
  );
};
