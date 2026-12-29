import type { MultiPolygon } from 'geojson';

export type Role = 'ADMIN' | 'AGRONOMIST' | 'FARMER';
export type Identity = { id: string; email: string; displayName: string; roles: Role[] };
export type Credentials = { email: string; password: string };
export type Tokens = {
  accessToken: string;
  tokenType: string;
  expiresIn: number;
  refreshToken: string;
  refreshExpiresAt: string;
};
type Source = { datasetKey: string; fileName: string; sha256: string };
export type Parcel = {
  id: string;
  sourceId: string;
  name: string;
  region: string;
  crop: string;
  farmId: string | null;
  areaHa: number | null;
  geometry: MultiPolygon;
  availableYears: number[];
  source: Source;
};
export type ParcelPage = {
  items: Parcel[];
  page: number;
  size: number;
  totalElements: number;
  totalPages: number;
};
export type Observation = {
  month: string;
  accepted: boolean;
  status: string;
  ndvi: number | null;
  savi: number | null;
  red: number | null;
  nir: number | null;
  validFraction: number | null;
  acquisitionDate: string | null;
  provider: string | null;
  source: Source;
};
export type History = { parcelId: string; year: number; items: Observation[]; validCount: number };
export type Viewer = { identity: Identity; demo: boolean };
export type AdminUser = { id: string; email: string; displayName: string; role: Role; enabled: boolean };
export type AdminUserPage = { items: AdminUser[]; page: number; size: number; totalElements: number; totalPages: number };
export type ParcelSummary = Pick<Parcel, 'id' | 'sourceId' | 'name' | 'region'>;
export type ParcelSummaryPage = { items: ParcelSummary[]; page: number; size: number; totalElements: number; totalPages: number };

export type Forecast = {
  id: string; parcelId: string; requestedBy: string; requestId: string;
  createdAt: string; targetMonth: string; predictedNdvi: number;
  modelVersion: string; preprocessingVersion: string; horizonMonths: 1;
  inputObservations: { month: string; ndvi: number; savi: number; red: number; nir: number; accepted: true }[];
  inputProvenance: Record<string, unknown>[]; warnings: string[];
};
export type ForecastPage = { items: Forecast[]; page: number; size: number; totalElements: number; totalPages: number };
