import { expect, test } from 'vitest';
import { decodePolyline } from './polyline';
import { formatMinutes } from './trip';

test('decodes the example from Google\'s polyline documentation', () => {
  expect(decodePolyline('_p~iF~ps|U_ulLnnqC_mqNvxq`@')).toEqual([[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]);
});

test('formats travel times', () => {
  expect([null, 45, 60, 158].map(formatMinutes)).toEqual(['—', '45 m', '1 h 0 m', '2 h 38 m']);
});
