import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { Map as LeafletMap } from 'leaflet';
import { afterEach, expect, test, vi } from 'vitest';
import { RouteMap } from './RouteMap';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test('opening the chat refits the route, unless the user has moved the map', async () => {
  // jsdom has no layout, so give the map a size
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(1000);
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(700);
  const fit = vi.spyOn(LeafletMap.prototype, 'fitBounds');

  const view = (chatOpen: boolean, city = 'Regina', lat = 50.4) => (
    <RouteMap
      origin={{ lat: 52.1, lng: -106.6, name: 'Saskatoon' }} destination={{ lat, lng: -104.6, name: city }}
      options={[]} selected="" onSelect={() => {}} chatOpen={chatOpen}
    />
  );
  const { rerender } = render(view(false));
  expect(fit).toHaveBeenCalledTimes(1);
  rerender(view(true));
  expect(fit).toHaveBeenCalledTimes(2); // not moved yet, so keep the route clear of the chat

  fireEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
  await new Promise(requestAnimationFrame); // Leaflet starts zooming on the next frame
  rerender(view(false));
  expect(fit).toHaveBeenCalledTimes(2);

  rerender(view(false, 'Winnipeg', 49.9));
  expect(fit).toHaveBeenCalledTimes(3); // a new trip is always shown
  rerender(view(true, 'Winnipeg', 49.9));
  expect(fit).toHaveBeenCalledTimes(4);
});
