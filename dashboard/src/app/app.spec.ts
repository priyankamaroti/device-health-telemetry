import { TestBed, discardPeriodicTasks, fakeAsync, tick } from '@angular/core/testing';
import { BehaviorSubject, Observable, of, throwError } from 'rxjs';
import { App } from './app';
import { Anomaly, Reading } from './data/models';
import { TelemetrySource } from './data/telemetry-source';

const START = Date.parse('2026-01-01T12:00:00Z');

function reading(deviceId: string, cpu: number, battery: number | null = 80): Reading {
  return {
    deviceId, cpu, battery, recordedAt: '2026-01-01T12:00:00Z',
    memory: 50, disk: 60, isCharging: false, batteryDrain: 0.2,
  };
}

class FakeSource extends TelemetrySource {
  readonly label = 'Test';
  time = START;
  devices$: Observable<Reading[]> = new BehaviorSubject([reading('a', 11), reading('b', 22, null)]);
  now = () => this.time;
  devices = () => this.devices$;
  readings = (id: string) => of([id === 'a' ? reading('a', 11) : reading('b', 22, null)]);
  anomalies = () => of<Anomaly[]>([]);
}

describe('App', () => {
  let source: FakeSource;

  function render() {
    TestBed.configureTestingModule({ providers: [{ provide: TelemetrySource, useValue: source }] });
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    fixture.detectChanges();
    return { fixture, page: fixture.nativeElement as HTMLElement };
  }

  beforeEach(() => (source = new FakeSource()));

  it('switches the charts when another device is chosen', () => {
    const { fixture, page } = render();
    expect(page.querySelector('.now')?.textContent).toContain('11');
    (page.querySelectorAll('ion-item')[1] as HTMLElement).click();
    fixture.detectChanges();
    fixture.detectChanges();
    expect(page.querySelector('.now')?.textContent).toContain('22');
  });

  it('leaves out the battery chart for a device without a battery', () => {
    const { fixture, page } = render();
    expect(page.querySelectorAll('app-line-chart').length).toBe(4);
    (page.querySelectorAll('ion-item')[1] as HTMLElement).click();
    fixture.detectChanges();
    fixture.detectChanges();
    expect(page.querySelectorAll('app-line-chart').length).toBe(3);
  });

  it('marks a silent device as not reporting even though no update arrives', fakeAsync(() => {
    const { fixture, page } = render();
    expect(page.querySelector('nav')?.textContent).toContain('Normal');
    source.time = START + 10 * 60 * 1000;
    tick(15_000);
    fixture.detectChanges();
    expect(page.querySelector('nav')?.textContent).toContain('Not reporting');
    discardPeriodicTasks();
  }));

  it('shows an error when the data cannot be read', () => {
    source.devices$ = throwError(() => new Error('permission denied'));
    expect(render().page.querySelector('.notice')?.textContent).toContain('permission denied');
  });
});
