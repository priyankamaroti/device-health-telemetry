import { Anomaly, Reading } from './models';

export type DeviceStatus = 'ok' | 'anomaly' | 'offline';

const HOUR = 60 * 60 * 1000;
const OFFLINE_AFTER = 5 * 60 * 1000;

/** Offline comes first: an old reading says nothing about how a device is now. */
export function deviceStatus(latest: Reading, anomalies: Anomaly[], now: number): DeviceStatus {
  if (now - Date.parse(latest.recordedAt) > OFFLINE_AFTER) return 'offline';
  const recent = anomalies.some(
    (a) => a.deviceId === latest.deviceId && now - Date.parse(a.recordedAt) <= HOUR,
  );
  return recent ? 'anomaly' : 'ok';
}
