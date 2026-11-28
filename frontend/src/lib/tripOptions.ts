import type { Message } from '../types/chat';

// shortcut: rough per-passenger factors in kg CO₂ per km; swap in an emissions API when accuracy matters
const KG_PER_KM: Record<string, number> = {
  walking: 0, bicycling: 0, transit: 0.04, motorcycle: 0.11, driving: 0.17, flight: 0.25,
};

export interface TripOption {
  mode: string;
  minutes: number | null;
  km: number | null;
  co2Kg: number | null;
  price?: string;
}

function parse(output?: string): any {
  try { return JSON.parse(output ?? ''); } catch { return null; }
}

/** ISO 8601 duration ("PT1H20M", "P1DT2H") to minutes. */
export function isoToMinutes(d?: string): number | null {
  const m = d?.match(/^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?$/);
  if (!m) return null;
  return (+(m[1] ?? 0)) * 1440 + (+(m[2] ?? 0)) * 60 + (+(m[3] ?? 0));
}

/** Latest route per ground mode plus the cheapest flight, from this thread's tool results, sorted by CO₂. */
export function buildTripOptions(messages: Message[]): TripOption[] {
  const ground = new Map<string, TripOption>();
  let flight: TripOption | null = null;

  for (const tool of messages.flatMap(m => m.tools ?? [])) {
    if (tool.status !== 'completed') continue;
    const out = parse(tool.output);
    if (!out || out.error) continue;

    if (tool.name === 'get_ground_route' && out.mode) {
      ground.set(out.mode, { mode: out.mode, minutes: out.duration_minutes ?? null, km: out.distance_km ?? null, co2Kg: null });
    } else if (tool.name === 'get_flight_options' && out.flights?.length) {
      const cheapest = [...out.flights].sort((a, b) => Number(a.price) - Number(b.price))[0];
      flight = { mode: 'flight', minutes: isoToMinutes(cheapest.total_duration), km: null, co2Kg: null, price: `${cheapest.price} ${cheapest.currency}` };
    }
  }

  const options = [...ground.values()];
  if (flight) {
    // shortcut: flights carry no distance, so use the longest ground route as a proxy
    const kms = options.map(o => o.km ?? 0);
    options.push({ ...flight, km: kms.length ? Math.max(...kms) : null });
  }

  return options
    .map(o => ({ ...o, co2Kg: o.km != null && o.mode in KG_PER_KM ? Math.round(o.km * KG_PER_KM[o.mode]) : null }))
    .sort((a, b) => (a.co2Kg ?? Infinity) - (b.co2Kg ?? Infinity));
}
