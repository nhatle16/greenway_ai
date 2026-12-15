import React from 'react';
import { Leaf } from 'lucide-react';
import { MODES, formatMinutes, type TripOption } from '../lib/trip';

interface OptionListProps {
  options: TripOption[];
  selected?: string;
  onSelect: (mode: string) => void;
}

/** Travel options as selectable cards, greenest first (the backend sorts them). */
export const OptionList: React.FC<OptionListProps> = ({ options, selected, onSelect }) => {
  const maxCo2 = Math.max(1, ...options.map(o => o.co2_kg));
  return (
    <>
      {options.map((o, i) => (
        <button
          type="button"
          key={o.mode}
          className={`trip-option ${i === 0 ? 'best' : ''} ${o.mode === selected ? 'selected' : ''}`}
          aria-pressed={o.mode === selected}
          onClick={() => onSelect(o.mode)}
          style={{ '--mode-color': MODES[o.mode]?.color ?? 'var(--accent)' } as React.CSSProperties}
        >
          <div className="trip-option-row">
            <span className="trip-option-mode">{MODES[o.mode]?.icon}{MODES[o.mode]?.label ?? o.mode}</span>
            {i === 0 && <span className="trip-badge"><Leaf size={11} /> Lowest CO₂</span>}
          </div>
          <div className="trip-option-meta">
            <span>{formatMinutes(o.duration_minutes)}</span>
            <span>{Math.round(o.distance_km)} km</span>
            <strong>{o.co2_kg} kg CO₂</strong>
          </div>
          <div className="trip-bar"><div style={{ width: `${(o.co2_kg / maxCo2) * 100}%` }} /></div>
        </button>
      ))}
    </>
  );
};
