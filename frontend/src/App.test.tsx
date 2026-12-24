import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { App } from './App';
import { SERVER_DOWN } from './lib/serverDown';
import type { StreamEvent } from './types/chat';

// jsdom has no layout, so Leaflet can't draw; show the route it was given instead
vi.mock('./components/RouteMap', () => ({
  RouteMap: ({ origin, destination }: { origin?: { name: string }; destination?: { name: string } }) => (
    <div data-testid="map">{origin && destination ? `${origin.name} → ${destination.name}` : 'no route'}</div>
  ),
}));

const OPTIONS = [
  { mode: 'transit', distance_km: 258, duration_minutes: 262, co2_kg: 27, saving_vs_driving_kg: 15.8 },
  { mode: 'driving', distance_km: 258, duration_minutes: 158, co2_kg: 42.8, saving_vs_driving_kg: 0 },
];
const COMPARISON = {
  origin: 'Saskatoon', destination: 'Regina', options: OPTIONS,
  origin_point: { lat: 52.1, lng: -106.6 }, destination_point: { lat: 50.4, lng: -104.6 },
};
const CHAT_TRIP = {
  active_trip: { origin: { city: 'Calgary', lat: 51, lng: -114 }, destination: { city: 'Banff', lat: 51.2, lng: -115.6 }, options: OPTIONS },
  facts: { diet: 'vegan' },
};

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const badGateway = () => new Response('', { status: 502 }); // what the dev proxy answers when the backend is down

/** A chat reply; `drop` breaks the connection at the end instead of closing it. */
function reply(events: StreamEvent[], { drop = false } = {}) {
  const bytes = new TextEncoder().encode(events.map(e => `data: ${JSON.stringify(e)}\n\n`).join(''));
  let at = 0;
  return new Response(new ReadableStream({
    pull(c) {
      // One byte at a time, so events and accented letters arrive split
      if (at < bytes.length) c.enqueue(bytes.slice(at, ++at));
      else if (drop) c.error(new TypeError('network error'));
      else c.close();
    },
  }));
}
const says = (content: string): StreamEvent[] => [{ type: 'stream', content }, { type: 'done', thread_id: null }];

// Each test replaces the answers it cares about
let server: { compare: () => Response; chat: () => Response; state: (threadId: string) => Response };
const fetchMock = vi.fn(async (input: string, init?: RequestInit) => {
  if (input.startsWith('/api/routes/compare')) return server.compare();
  if (input === '/api/chat/stream') return server.chat();
  if (init?.method === 'DELETE') return new Response(null, { status: 204 });
  return server.state(input.split('/')[3]);
});

beforeEach(() => {
  localStorage.clear();
  fetchMock.mockClear();
  vi.stubGlobal('fetch', fetchMock);
  Element.prototype.scrollTo = () => {}; // missing in jsdom
  server = { compare: () => json(COMPARISON), chat: () => reply(says('Hello!')), state: () => json({ facts: {} }) };
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const map = () => screen.getByTestId('map').textContent;
const button = (name: string | RegExp) => screen.getByRole('button', { name });

function search(from = 'Saskatoon', to = 'Regina') {
  fireEvent.change(screen.getByLabelText('From'), { target: { value: from } });
  fireEvent.change(screen.getByLabelText('To'), { target: { value: to } });
  fireEvent.click(button('Compare routes'));
}

function send(text: string) {
  const box = screen.getByPlaceholderText('Ask Greenway AI…');
  fireEvent.change(box, { target: { value: text } });
  fireEvent.click(button('Send'));
}

const chatRequests = () =>
  fetchMock.mock.calls.filter(([url]) => url === '/api/chat/stream').map(([, init]) => JSON.parse(String(init?.body)));

function openChat() {
  render(<App />);
  fireEvent.click(button('Ask Greenway'));
}

test('a map search lists the options, greenest first, and draws the route', async () => {
  render(<App />);
  expect(map()).toBe('no route');
  search('Saskatoon', 'Regina & area');

  await waitFor(() => expect(map()).toBe('Saskatoon → Regina'));
  const query = new URL(fetchMock.mock.calls.at(-1)![0], 'http://x').searchParams;
  expect(Object.fromEntries(query)).toEqual({ origin: 'Saskatoon', destination: 'Regina & area' });
  expect(button(/Public transit/).textContent).toContain('Lowest CO₂');
  expect(button(/Public transit/).getAttribute('aria-pressed')).toBe('true');

  fireEvent.click(button(/Car/));
  expect(button(/Car/).getAttribute('aria-pressed')).toBe('true');
});

test('swap exchanges the two places', () => {
  render(<App />);
  fireEvent.change(screen.getByLabelText('From'), { target: { value: 'Saskatoon' } });
  fireEvent.change(screen.getByLabelText('To'), { target: { value: 'Regina' } });
  fireEvent.click(button('Swap start and destination'));
  expect(screen.getByLabelText<HTMLInputElement>('From').value).toBe('Regina');
  expect(screen.getByLabelText<HTMLInputElement>('To').value).toBe('Saskatoon');
});

test.each([
  ['the backend is down', badGateway, SERVER_DOWN],
  ['the connection fails', () => { throw new TypeError('Failed to fetch'); }, SERVER_DOWN],
  ['a place is unknown', () => json({ detail: "Could not locate 'Nowhere'" }, 404), "Could not locate 'Nowhere'"],
])('the map explains it when %s', async (_, compare, message) => {
  server.compare = compare;
  render(<App />);
  search();
  expect((await screen.findByRole('alert')).textContent).toBe(message);
});

test('the chatbot shows a streamed reply and the tool it used', async () => {
  server.chat = () => reply([
    { type: 'meta', thread_id: null },
    { type: 'tool_start', tool: 'geocode', run_id: 'r1', input: 'Montréal' },
    { type: 'tool_end', tool: 'geocode', run_id: 'r1', output: 'ok' },
    { type: 'stream', content: 'Bonjour ' },
    ...says('Montréal'),
  ]);
  openChat();
  send('Hi');

  await screen.findByText('Bonjour Montréal');
  expect(button('Geocode')).toBeTruthy();
  expect(chatRequests()[0]).toEqual({
    message: 'Hi',
    thread_id: localStorage.getItem('greenway_active_thread_id'),
    user_id: localStorage.getItem('greenway_user_id'),
  });
});

test('the chatbot is told which route the map shows, without showing that in the chat', async () => {
  openChat();
  search();
  await waitFor(() => expect(map()).toBe('Saskatoon → Regina'));
  send('How long is this trip?');

  await screen.findByText('Hello!');
  expect(chatRequests()[0].message).toContain('(The map currently shows the route from Saskatoon to Regina.)');
  expect(screen.queryByText(/The map currently shows/)).toBeNull();
});

test.each([
  ['the backend is down', badGateway, null],
  ['the connection drops mid-reply', () => reply([{ type: 'stream', content: 'Half an answer' }], { drop: true }), 'Half an answer'],
])('the chatbot explains it when %s', async (_, chat, kept) => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  server.chat = chat;
  openChat();
  send('Hi');
  await screen.findByText(SERVER_DOWN);
  if (kept) expect(screen.getByText(kept)).toBeTruthy();
});

test('a trip planned in the chat replaces an earlier map search', async () => {
  openChat();
  search();
  await waitFor(() => expect(map()).toBe('Saskatoon → Regina'));

  server.state = () => json(CHAT_TRIP);
  send('Calgary to Banff');
  await waitFor(() => expect(map()).toBe('Calgary → Banff'));
  expect(screen.getByLabelText<HTMLInputElement>('From').value).toBe('Calgary');
  expect(screen.getByText('diet: vegan')).toBeTruthy();
});

test('asking the chat for the same trip again brings it back to the map', async () => {
  const compared = (id: string) => () => json({ active_trip: { ...CHAT_TRIP.active_trip, comparison_id: id } });
  server.state = compared('first');
  openChat();
  await waitFor(() => expect(map()).toBe('Calgary → Banff'));
  search();
  await waitFor(() => expect(map()).toBe('Saskatoon → Regina'));

  send('Thanks'); // no new comparison, so the search stays
  await screen.findByText('Hello!');
  await waitFor(() => expect(fetchMock.mock.calls.filter(([url]) => url.includes('/state')).length).toBe(2));
  expect(map()).toBe('Saskatoon → Regina');

  server.state = compared('second');
  send('Show Calgary to Banff again');
  await waitFor(() => expect(map()).toBe('Calgary → Banff'));
});

test('another conversation never shows the previous one\'s trip', async () => {
  server.state = () => json(CHAT_TRIP);
  openChat();
  await waitFor(() => expect(map()).toBe('Calgary → Banff'));

  server.state = badGateway;
  fireEvent.click(button('New chat'));
  expect(map()).toBe('no route');
});

test('conversations survive a reload, and deleting one also erases it on the server', async () => {
  openChat();
  send('Trip to Regina');
  await screen.findByText('Hello!');
  const id = localStorage.getItem('greenway_active_thread_id');

  cleanup();
  openChat();
  expect(screen.getByText('Hello!')).toBeTruthy();

  fireEvent.click(button('Conversations'));
  fireEvent.click(button('Delete Trip to Regina'));
  expect(fetchMock).toHaveBeenCalledWith(`/api/threads/${id}`, { method: 'DELETE' });
  expect(within(screen.getByRole('dialog')).queryByText('Trip to Regina')).toBeNull();
});
