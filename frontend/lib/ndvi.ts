import type { History } from './contracts';

const labels = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sept', 'Oct', 'Nov', 'Déc'];

export function monthlySeries(history: History) {
  const observations = new Map(history.items.map((item) => [item.month, item]));
  return labels.map((label, index) => {
    const month = `${history.year}-${String(index + 1).padStart(2, '0')}`;
    const observation = observations.get(month);
    return { month, label, ndvi: observation?.accepted ? observation.ndvi : null };
  });
}
