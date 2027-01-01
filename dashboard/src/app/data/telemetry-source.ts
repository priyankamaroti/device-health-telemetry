import { Observable } from 'rxjs';
import { Anomaly, Reading } from './models';

/** How many readings each chart shows. */
export const HISTORY_SIZE = 120;
export const ANOMALY_FEED_SIZE = 50;

/**
 * Where the dashboard gets its data. The screen depends only on this class, so
 * the Firestore and demo versions can be swapped without touching it.
 */
export abstract class TelemetrySource {
  abstract readonly label: string;
  /** The current time as this source sees it. A replay runs on its own clock. */
  abstract now(): number;
  /** The newest reading of every device. */
  abstract devices(): Observable<Reading[]>;
  /** Recent readings of one device, oldest first. */
  abstract readings(deviceId: string): Observable<Reading[]>;
  /** Recent anomalies across all devices, newest first. */
  abstract anomalies(): Observable<Anomaly[]>;
}
