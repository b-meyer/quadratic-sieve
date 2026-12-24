/**
 * Groups digits in threes: 62400206200153 → 62,400,206,200,153.
 */
export function fmt(n: string | number | bigint) {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

/**
 * Q(x) = x² mod N, the value a relation factors.
 */
export function qOf(x: string | bigint, n: string) {
  return String(BigInt(x) ** 2n % BigInt(n));
}

const round = (v: number) => Math.round(v * 100) / 100;

/**
 * One SVG path holding a rounded box at every given corner, so a whole matrix layer is one element.
 */
export function boxes(corners: number[][], w: number, h: number, r = 0) {
  const arc = (dx: number, dy: number) => (r ? `a${r} ${r} 0 0 1 ${dx} ${dy}` : '');
  const [iw, ih] = [round(w - 2 * r), round(h - 2 * r)];
  const shape = `h${iw}${arc(r, r)}v${ih}${arc(-r, r)}h${-iw}${arc(-r, -r)}v${-ih}${arc(r, -r)}z`;
  return corners.map(([x, y]) => `M${round(x + r)} ${round(y)}${shape}`).join('');
}
