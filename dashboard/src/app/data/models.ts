/** One reading, as written to Firestore by pipeline/telemetry/publish.py. */
export interface Reading {
  deviceId: string;
  recordedAt: string; // UTC, ISO 8601
  cpu: number;
  memory: number;
  disk: number;
  battery: number | null; // null on machines without a battery
  isCharging: boolean | null;
  batteryDrain: number | null;
}

export interface Anomaly {
  deviceId: string;
  recordedAt: string;
  metric: string;
  value: number;
  baseline: number;
  zScore: number;
}

export type SignalKey = 'cpu' | 'memory' | 'disk' | 'battery';

export interface SignalInfo {
  key: SignalKey;
  label: string;
  /** Name of the pipeline metric whose anomalies belong on this chart. */
  metric: string;
}

export const SIGNALS: SignalInfo[] = [
  { key: 'cpu', label: 'CPU', metric: 'cpu_pct' },
  { key: 'memory', label: 'Memory', metric: 'memory_pct' },
  { key: 'disk', label: 'Disk used', metric: 'disk_pct' },
  { key: 'battery', label: 'Battery', metric: 'battery_drain_per_min' },
];
