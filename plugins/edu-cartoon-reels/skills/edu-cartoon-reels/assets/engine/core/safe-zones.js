// Безопасные зоны 1080x1920. Числа в пикселях от края кадра.
// Источник: сводки adaptlypost.com / reap.video (2026). Это редакционные ориентиры, не официальные спеки платформ.
// universal = объединение трёх платформ с запасом: под ним текст не перекрывается кнопками/подписью ни в одной.
export const W = 1080;
export const H = 1920;
export const SAFE_ZONES = {
  tiktok:    { top: 108, bottom: 320, left: 60, right: 120 },
  reels:     { top: 210, bottom: 310, left: 0,  right: 84 },
  shorts:    { top: 120, bottom: 300, left: 0,  right: 96 },
  universal: { top: 220, bottom: 420, left: 60, right: 140 },
};
// Прямоугольник, внутри которого рисуется весь важный текст.
export function contentBox(platform = 'universal', pad = 24) {
  const z = SAFE_ZONES[platform] || SAFE_ZONES.universal;
  return { x0: Math.max(z.left + pad, 60), x1: W - z.right - pad, y0: z.top + pad, y1: H - z.bottom - pad, zone: z };
}
