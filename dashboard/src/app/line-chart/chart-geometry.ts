/** Pure functions behind the chart, kept apart from the component for testing. */
export interface Point {
  time: number;
  value: number;
}

export interface Scale {
  x: (time: number) => number;
  y: (value: number) => number;
}

/** Map times onto 0..width and 0-100 percent onto height..0 (SVG y points down). */
export function makeScale(points: Point[], width: number, height: number): Scale {
  const start = points[0]?.time ?? 0;
  const span = (points.at(-1)?.time ?? 0) - start || 1;
  return {
    x: (time) => ((time - start) / span) * width,
    y: (value) => height - (value / 100) * height,
  };
}

/**
 * Build the SVG path. The line breaks where a device went quiet, because drawing
 * straight across would suggest data that was never recorded.
 */
export function linePath(points: Point[], scale: Scale): string {
  const gap = typicalStep(points) * 5;
  return points
    .map((p, i) => {
      const startsNewLine = i === 0 || p.time - points[i - 1].time > gap;
      return `${startsNewLine ? 'M' : 'L'}${scale.x(p.time).toFixed(1)},${scale.y(p.value).toFixed(1)}`;
    })
    .join('');
}

function typicalStep(points: Point[]): number {
  const steps = points.slice(1).map((p, i) => p.time - points[i].time).sort((a, b) => a - b);
  return steps[Math.floor(steps.length / 2)] ?? 0;
}

/** Index of the point closest to an x position, or -1 if there are no points. */
export function nearestIndex(points: Point[], scale: Scale, x: number): number {
  let best = -1;
  let bestDistance = Infinity;
  points.forEach((p, i) => {
    const distance = Math.abs(scale.x(p.time) - x);
    if (distance < bestDistance) {
      best = i;
      bestDistance = distance;
    }
  });
  return best;
}
