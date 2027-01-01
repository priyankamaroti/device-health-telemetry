import { ChangeDetectionStrategy, Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  IonApp, IonBadge, IonContent, IonHeader, IonIcon, IonItem, IonLabel, IonList, IonSpinner,
  IonTitle, IonToolbar,
} from '@ionic/angular/standalone';
import { addIcons } from 'ionicons';
import { alertCircle, checkmarkCircle, cloudOffline } from 'ionicons/icons';
import { EMPTY, Observable, catchError, interval, of, startWith, switchMap } from 'rxjs';
import { Anomaly, Reading, SIGNALS, SignalInfo } from './data/models';
import { TelemetrySource } from './data/telemetry-source';
import { DeviceStatus, deviceStatus } from './data/device-status';
import { LineChart } from './line-chart/line-chart';

const STATUS_VIEW: Record<DeviceStatus, { icon: string; text: string }> = {
  ok: { icon: 'checkmark-circle', text: 'Normal' },
  anomaly: { icon: 'alert-circle', text: 'Anomaly in last hour' },
  offline: { icon: 'cloud-offline', text: 'Not reporting' },
};

@Component({
  selector: 'app-root',
  imports: [
    DatePipe, DecimalPipe, IonApp, IonBadge, IonContent, IonHeader, IonIcon, IonItem, IonLabel,
    IonList, IonSpinner, IonTitle, IonToolbar, LineChart,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  protected readonly source = inject(TelemetrySource);
  protected readonly error = signal<string | null>(null);

  protected readonly devices = toSignal(this.watch(this.source.devices()));
  protected readonly anomalies = toSignal(this.watch(this.source.anomalies()), {
    initialValue: [] as Anomaly[],
  });

  /** The chosen device. Defaults to the first one, and survives list updates. */
  protected readonly selectedId = linkedSignal<Reading[] | undefined, string | null>({
    source: this.devices,
    computation: (devices, previous) => previous?.value ?? devices?.[0]?.deviceId ?? null,
  });

  /** switchMap drops the old device's listener whenever the selection changes. */
  protected readonly readings = toSignal(
    toObservable(this.selectedId).pipe(
      switchMap((id) =>
        id ? this.watch(this.source.readings(id)).pipe(startWith([] as Reading[])) : of([]),
      ),
    ),
    { initialValue: [] as Reading[] },
  );

  /**
   * Re-read the clock every 15 seconds. A device that stops reporting sends no
   * update, so without this its status would stay "Normal" forever.
   * It starts at -1 because interval() first emits 0, and a signal ignores a
   * value equal to the one it already holds.
   */
  private readonly clockTick = toSignal(interval(15_000), { initialValue: -1 });

  protected readonly deviceRows = computed(() => {
    this.clockTick();
    const now = this.source.now();
    return (this.devices() ?? []).map((reading) => ({
      reading,
      ...STATUS_VIEW[deviceStatus(reading, this.anomalies(), now)],
    }));
  });

  protected readonly charts = computed(() => {
    const readings = this.readings();
    const mine = this.anomalies().filter((a) => a.deviceId === this.selectedId());
    return SIGNALS.map((signalInfo) => ({
      ...signalInfo,
      points: readings.flatMap((r) => {
        const value = r[signalInfo.key];
        return value === null ? [] : [{ time: Date.parse(r.recordedAt), value }];
      }),
      anomalies: mine.filter((a) => a.metric === signalInfo.metric),
    })).filter((chart) => chart.points.length > 0);
  });

  protected readonly newestFirst = computed(() => this.readings().slice(-10).reverse());

  constructor() {
    addIcons({ alertCircle, checkmarkCircle, cloudOffline });
  }

  protected signalFor(metric: string): SignalInfo | undefined {
    return SIGNALS.find((s) => s.metric === metric);
  }

  private watch<T>(stream: Observable<T>): Observable<T> {
    return stream.pipe(
      catchError((e: unknown) => {
        this.error.set(e instanceof Error ? e.message : String(e));
        return EMPTY;
      }),
    );
  }
}
