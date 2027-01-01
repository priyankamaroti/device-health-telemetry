import { deviceStatus } from './device-status';
import { Anomaly, Reading } from './models';

describe('deviceStatus', () => {
  const now = Date.parse('2026-01-01T12:00:00Z');
  const reading = (recordedAt: string) => ({ deviceId: 'a', recordedAt }) as Reading;
  const anomaly = (deviceId: string, recordedAt: string) => ({ deviceId, recordedAt }) as Anomaly;
  const fresh = reading('2026-01-01T11:59:00Z');

  it('is ok with a fresh reading and no anomalies', () => {
    expect(deviceStatus(fresh, [], now)).toBe('ok');
  });

  it('reports an anomaly from the last hour', () => {
    expect(deviceStatus(fresh, [anomaly('a', '2026-01-01T11:30:00Z')], now)).toBe('anomaly');
  });

  it('ignores old anomalies and those of other devices', () => {
    const others = [anomaly('a', '2026-01-01T10:00:00Z'), anomaly('b', '2026-01-01T11:59:00Z')];
    expect(deviceStatus(fresh, others, now)).toBe('ok');
  });

  it('is offline when the last reading is old, even with a recent anomaly', () => {
    const stale = reading('2026-01-01T11:50:00Z');
    expect(deviceStatus(stale, [anomaly('a', '2026-01-01T11:50:00Z')], now)).toBe('offline');
  });
});
