import type { Credentials, History, Identity, Parcel, ParcelPage } from './contracts';

const source = { datasetKey: 'demo-not-scientific', fileName: 'demo.geojson', sha256: '0'.repeat(64) };
const demoAccounts: ReadonlyArray<Identity & { password: string }> = [
  { id: '88888888-8888-4888-8888-888888888888', email: 'demo@olivesmart.test', password: 'OliveDemo2026', displayName: 'Soufiane Démo', roles: ['FARMER'] },
  { id: '99999999-9999-4999-8999-999999999999', email: 'vide@olivesmart.test', password: 'OliveDemo2026', displayName: 'Compte sans parcelle', roles: ['FARMER'] },
];

function demoParcel(id: string, sourceId: string, name: string, areaHa: number,
  ring: number[][], availableYears: number[]): Parcel {
  return {
    id, sourceId, name, areaHa, region: 'Marrakech-Safi', crop: 'Oliviers',
    farmId: null, geometry: { type: 'MultiPolygon', coordinates: [[ring]] }, availableYears, source,
  };
}

const demoParcels = [
  demoParcel('11111111-1111-4111-8111-111111111111', 'DEMO_001', 'Oliveraie Al Haouz', 14.8,
    [[-8.035, 31.539], [-8.029, 31.541], [-8.027, 31.535], [-8.033, 31.534], [-8.035, 31.539]], [2024, 2025]),
  demoParcel('22222222-2222-4222-8222-222222222222', 'DEMO_002', 'Verger de Tameslohte', 8.2,
    [[-8.11, 31.51], [-8.105, 31.514], [-8.099, 31.51], [-8.102, 31.506], [-8.11, 31.51]], [2025]),
  demoParcel('33333333-3333-4333-8333-333333333333', 'DEMO_003', 'Parcelle d’Agafay', 5.6,
    [[-8.168, 31.49], [-8.158, 31.493], [-8.154, 31.487], [-8.164, 31.484], [-8.168, 31.49]], []),
];

export function demoLogin(credentials: Credentials): Identity | undefined {
  const account = demoAccounts.find(({ email, password }) =>
    email === credentials.email.toLowerCase() && password === credentials.password);
  if (!account) return;
  const { id, email, displayName, roles } = account;
  return { id, email, displayName, roles };
}

function visibleParcels(identity: Identity) {
  return identity.id === demoAccounts[0].id ? demoParcels : [];
}

export function demoParcelPage(identity: Identity, page: number, size: number): ParcelPage {
  const parcels = visibleParcels(identity);
  return { items: parcels.slice(page * size, (page + 1) * size), page, size,
    totalElements: parcels.length, totalPages: Math.ceil(parcels.length / size) };
}

export function demoParcelDetail(identity: Identity, id: string) {
  return visibleParcels(identity).find((parcel) => parcel.id === id);
}

export function demoHistory(parcel: Parcel, year: number): History {
  const values = year === 2025
    ? [0.49, 0.55, 0.66, 0.72, null, undefined, 0.58, 0.55, 0.61, 0.65, 0.58, 0.52]
    : [0.41, 0.46, 0.53, 0.64, 0.68, 0.63, 0.59, 0.52, 0.51, undefined, 0.53, 0.47];
  const items = parcel.availableYears.includes(year) ? values.flatMap((ndvi, index) => {
    if (ndvi === undefined) return [];
    const month = `${year}-${String(index + 1).padStart(2, '0')}`;
    return [{
      month, ndvi, accepted: ndvi !== null, status: ndvi === null ? 'missing_demo_not_scientific' : 'demo_not_scientific',
      savi: null, red: null, nir: null, validFraction: null,
      acquisitionDate: ndvi === null ? null : `${month}-15T10:00:00Z`,
      provider: ndvi === null ? null : 'DEMO', source,
    }];
  }) : [];
  return { parcelId: parcel.id, year, items, validCount: items.filter((item) => item.accepted).length };
}
