import { Point, linePath, makeScale, nearestIndex } from './chart-geometry';

describe('chart geometry', () => {
  const points = (...times: number[]): Point[] => times.map((time) => ({ time, value: 50 }));

  it('puts 0% at the bottom and 100% at the top', () => {
    const scale = makeScale(points(0, 10), 200, 100);
    expect(scale.y(0)).toBe(100);
    expect(scale.y(100)).toBe(0);
    expect(scale.x(5)).toBe(100);
  });

  it('draws one unbroken line for steady readings', () => {
    const p = points(0, 1, 2, 3);
    expect(linePath(p, makeScale(p, 300, 100)).match(/M/g)?.length).toBe(1);
  });

  it('breaks the line where readings are missing', () => {
    const p = points(0, 1, 2, 30, 31, 32);
    expect(linePath(p, makeScale(p, 300, 100)).match(/M/g)?.length).toBe(2);
  });

  it('copes with zero or one reading', () => {
    expect(linePath([], makeScale([], 300, 100))).toBe('');
    expect(linePath(points(5), makeScale(points(5), 300, 100))).toBe('M0.0,50.0');
  });

  it('finds the reading nearest to the pointer', () => {
    const p = points(0, 10, 20);
    const scale = makeScale(p, 200, 100);
    expect(nearestIndex(p, scale, 95)).toBe(1);
    expect(nearestIndex([], scale, 95)).toBe(-1);
  });
});
