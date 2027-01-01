import { Injectable } from '@angular/core';
import { Observable, from, map, shareReplay, switchMap, timer } from 'rxjs';
import { Anomaly, Reading } from './models';
import { ANOMALY_FEED_SIZE, HISTORY_SIZE, TelemetrySource } from './telemetry-source';

interface DemoData {
  readings: Reading[];
  anomalies: Anomaly[];
}

const TICK_MS = 2000;

/**
 * Replays real pipeline output at one recorded minute every two seconds, so the
 * dashboard can be shown without a Firebase project.
 */
@Injectable()
export class DemoSource extends TelemetrySource {
  readonly label = 'Demo replay';
  private clock = '';

  /** Everything recorded up to the replay's current time. */
  private readonly visible = from(
    fetch('demo-data.json').then((r) => {
      if (!r.ok) throw new Error(`demo-data.json: HTTP ${r.status}`);
      return r.json() as Promise<DemoData>;
    }),
  ).pipe(
    switchMap((data) => {
      const times = [...new Set(data.readings.map((r) => r.recordedAt))].sort();
      const first = Math.floor(times.length * 0.6); // start with some history on screen
      return timer(0, TICK_MS).pipe(
        map((tick) => {
          this.clock = times[first + (tick % (times.length - first))]; // loops at the end
          return {
            readings: data.readings.filter((r) => r.recordedAt <= this.clock),
            anomalies: data.anomalies.filter((a) => a.recordedAt <= this.clock),
          };
        }),
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  now(): number {
    return Date.parse(this.clock);
  }

  devices(): Observable<Reading[]> {
    return this.visible.pipe(
      map(({ readings }) => {
        const latest = new Map(readings.map((r) => [r.deviceId, r]));
        return [...latest.values()].sort((a, b) => a.deviceId.localeCompare(b.deviceId));
      }),
    );
  }

  readings(deviceId: string): Observable<Reading[]> {
    return this.visible.pipe(
      map(({ readings }) => readings.filter((r) => r.deviceId === deviceId).slice(-HISTORY_SIZE)),
    );
  }

  anomalies(): Observable<Anomaly[]> {
    return this.visible.pipe(
      map(({ anomalies }) => anomalies.slice(-ANOMALY_FEED_SIZE).reverse()),
    );
  }
}
