import {
  ChangeDetectionStrategy, Component, ElementRef, computed, effect, input, signal, viewChild,
} from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { Anomaly } from '../data/models';
import { Point, linePath, makeScale, nearestIndex } from './chart-geometry';

const HEIGHT = 120;

@Component({
  selector: 'app-line-chart',
  imports: [DatePipe, DecimalPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './line-chart.html',
  styleUrl: './line-chart.scss',
})
export class LineChart {
  readonly label = input.required<string>();
  readonly points = input.required<Point[]>();
  readonly anomalies = input<Anomaly[]>([]);

  protected readonly height = HEIGHT;
  protected readonly gridValues = [0, 50, 100];
  protected readonly width = signal(300);
  private readonly pointerX = signal<number | null>(null);
  private readonly plot = viewChild.required<ElementRef<HTMLElement>>('plot');

  protected readonly scale = computed(() => makeScale(this.points(), this.width(), HEIGHT));
  protected readonly path = computed(() => linePath(this.points(), this.scale()));
  protected readonly latest = computed(() => this.points().at(-1));

  /** Each anomaly placed on the line, at the reading it belongs to. */
  protected readonly markers = computed(() => {
    const byTime = new Map(this.points().map((p) => [p.time, p]));
    return this.anomalies().flatMap((anomaly) => {
      const point = byTime.get(Date.parse(anomaly.recordedAt));
      return point ? [{ anomaly, ...point }] : [];
    });
  });

  protected readonly hovered = computed(() => {
    const x = this.pointerX();
    if (x === null) return null;
    const point = this.points()[nearestIndex(this.points(), this.scale(), x)];
    if (!point) return null;
    return { ...point, anomaly: this.markers().find((m) => m.time === point.time)?.anomaly };
  });

  constructor() {
    effect((onCleanup) => {
      const observer = new ResizeObserver(([entry]) => this.width.set(entry.contentRect.width));
      observer.observe(this.plot().nativeElement);
      onCleanup(() => observer.disconnect());
    });
  }

  protected onPointerMove(event: PointerEvent): void {
    const box = this.plot().nativeElement.getBoundingClientRect();
    this.pointerX.set(event.clientX - box.left);
  }

  protected onPointerLeave(): void {
    this.pointerX.set(null);
  }
}
