'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react';
import type { History, Parcel, Viewer } from '../lib/contracts';
import { post, request, RequestError } from '../lib/client';
import ForecastPanel from './forecast-panel';
import { monthlySeries } from '../lib/ndvi';
import Dashboard, { type View } from './dashboard';
import AppShell from './app-shell';
import AdminManagement from './admin-management';

const ParcelMap = dynamic(() => import('./parcel-map'), {
  ssr: false, loading: () => <p className="status">Chargement de la carte…</p>,
});
const NdviChart = dynamic(() => import('./ndvi-chart'), {
  ssr: false, loading: () => <p className="status">Chargement de la courbe…</p>,
});
const quantity = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 });
const errorMessage = (error: unknown) => error instanceof Error ? error.message : 'Une erreur est survenue.';
const area = (value: number | null) => value === null ? 'Non renseignée' : `${quantity.format(value)} ha`;

function useResource<T>(path: string, onExpire: () => void) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: T; error?: string }>();
  const key = `${path}:${attempt}`;
  useEffect(() => {
    const controller = new AbortController();
    request<T>(path, { signal: controller.signal }).then(
      (data) => setResult({ key, data }),
      (error) => {
        if (controller.signal.aborted) return;
        if (error instanceof RequestError && error.status === 401) onExpire();
        setResult({ key, error: errorMessage(error) });
      },
    );
    return () => controller.abort();
  }, [key, path, onExpire]);
  return { ...(result?.key === key ? result : {}), retry: () => setAttempt(attempt + 1) };
}

function Status({ error, retry, children }: { error?: string; retry?: () => void; children?: ReactNode }) {
  if (error) return <div className="status error" role="alert">
    <p>{error}</p>{retry && <button className="button secondary" onClick={retry}>Réessayer</button>}
  </div>;
  return <p className="status" role="status">{children}</p>;
}

function Brand() {
  return <Link href="/" className="brand"><span className="brand-icon" aria-hidden="true" /><span>OliveSmart</span></Link>;
}

function Login({ demo, onLogin, notice }: { demo: boolean; onLogin: (viewer: Viewer) => void; notice: string }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError('');
    try {
      onLogin(await post<Viewer>('login', { email, password }));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return <main className="login">
    <aside className="login-side">
      <Brand />
      <div><h1>Vos parcelles,<br />au fil des saisons.</h1>
        <p>Consultez vos vergers sur la carte et retrouvez leurs observations NDVI mois par mois.</p></div>
    </aside>
    <div className="login-main"><div className="login-card">
      {demo && <p className="demo-tag">Démonstration · Données simulées</p>}
      <h2>Connexion</h2>
      <p className="muted">Accédez à votre espace OliveSmart.</p>
      {(error || notice) && <p role="alert" className="form-alert">{error || notice}</p>}
      <form className="login-form" onSubmit={submit}>
        <label>Adresse email<input name="email" type="email" autoComplete="username" required maxLength={254}
          value={email} onChange={(event) => setEmail(event.target.value)} placeholder="vous@exemple.ma" /></label>
        <label>Mot de passe<input name="password" type="password" autoComplete="current-password" required maxLength={128}
          value={password} onChange={(event) => setPassword(event.target.value)} /></label>
        <button className="button primary" disabled={pending}>{pending ? 'Connexion…' : 'Se connecter'}</button>
        {demo && <button className="button secondary" type="button" disabled={pending} onClick={() => {
          setEmail('demo@olivesmart.test'); setPassword('OliveDemo2026');
        }}>Remplir les identifiants de démo</button>}
      </form>
    </div></div>
  </main>;
}

function Observations({ parcelId, year, onExpire }: { parcelId: string; year: number; onExpire: () => void }) {
  const history = useResource<History>(`parcels/${parcelId}/observations?year=${year}`, onExpire);
  if (history.error) return <Status error={history.error} retry={history.retry} />;
  if (!history.data) return <Status>Chargement des observations…</Status>;
  const points = monthlySeries(history.data);
  if (points.every((point) => point.ndvi === null)) return <Status>Aucune observation NDVI disponible pour {year}.</Status>;
  const latest = points.filter(point => point.ndvi !== null).at(-1)!;
  const previous = points.find(point => point.month === `${year}-${String(Number(latest.month.slice(5)) - 1).padStart(2, '0')}`);
  const delta = previous?.ndvi != null ? latest.ndvi! - previous.ndvi : null;
  return <>
    <div className="observation-summary"><div><small>Dernier NDVI de {year}</small><strong>{quantity.format(latest.ndvi!)}</strong><small>{latest.month}</small></div><div><small>Variation sur le mois précédent</small><strong>{delta === null ? '—' : `${delta > 0 ? '+' : ''}${quantity.format(delta)}`}</strong><small>{delta === null ? 'Comparaison indisponible' : 'Écart de NDVI observé'}</small></div><div><small>Mois avec mesure</small><strong>{points.filter(point => point.ndvi !== null).length} / 12</strong><small>Sans interpolation</small></div></div>
    <NdviChart history={history.data} />
    <details className="observations"><summary>Voir les observations mensuelles</summary>
      <table><thead><tr><th scope="col">Mois</th><th scope="col">NDVI</th></tr></thead>
        <tbody>{points.map(({ month, label, ndvi }) => <tr key={month}>
          <th scope="row">{label}</th><td>{ndvi === null ? 'Sans mesure' : quantity.format(ndvi)}</td>
        </tr>)}</tbody>
      </table></details>
  </>;
}

function ParcelDetail({ parcel, onExpire, viewerId, demo }: { parcel: Parcel; onExpire: () => void; viewerId: string; demo: boolean }) {
  const years = [...parcel.availableYears].sort((a, b) => b - a);
  const [selectedYear, setSelectedYear] = useState(years[0]);
  const [mappedParcel] = useState([parcel]);
  return <>
    <Link href="/" className="back">← Toutes les parcelles</Link>
    <div className="page-title"><h1>{parcel.name}</h1>
      <p>{parcel.region ?? 'Région non renseignée'}</p></div>
    <div className="detail-summary"><div><small>Superficie</small><strong>{area(parcel.areaHa)}</strong></div><div><small>Culture</small><strong>{parcel.crop ?? 'Non renseignée'}</strong></div><div><small>Années disponibles</small><strong>{years.length ? `${years.at(-1)} – ${years[0]}` : 'Sans historique'}</strong></div><div><small>Horizon de prévision</small><strong>Le mois suivant</strong></div></div>
    <div className="detail-grid">
      <section className="surface chart-panel" aria-labelledby="ndvi-title">
        <div className="section-heading">
          <div><h2 id="ndvi-title">Historique NDVI</h2><p>Observations mensuelles</p></div>
          {years.length > 0 && <label className="year">Année<select value={selectedYear}
            onChange={(event) => setSelectedYear(Number(event.target.value))}>
            {years.map((year) => <option key={year} value={year}>{year}</option>)}
          </select></label>}
        </div>
        {selectedYear ? <Observations parcelId={parcel.id} year={selectedYear} onExpire={onExpire} />
          : <Status>Aucune observation NDVI disponible pour cette parcelle.</Status>}
      </section>
      <aside className="surface map-panel detail-map" aria-labelledby="geometry-title">
        <div className="section-heading"><h2 id="geometry-title">Contour de la parcelle</h2></div>
        <ParcelMap parcels={mappedParcel} />
        <dl className="facts"><div><dt>Superficie</dt><dd>{area(parcel.areaHa)}</dd></div>
          <div><dt>Culture</dt><dd>{parcel.crop ?? 'Non renseignée'}</dd></div>
          <div><dt>Référence</dt><dd>{parcel.sourceId}</dd></div></dl>
      </aside>
    </div>
    <ForecastPanel key={parcel.id} parcel={parcel} viewerId={viewerId} demo={demo} onExpire={onExpire} />
  </>;
}

function ParcelScreen({ id, onExpire, viewerId, demo }: { id: string; onExpire: () => void; viewerId: string; demo: boolean }) {
  const parcel = useResource<Parcel>(`parcels/${encodeURIComponent(id)}`, onExpire);
  if (parcel.data) return <ParcelDetail key={parcel.data.id} parcel={parcel.data} onExpire={onExpire} viewerId={viewerId} demo={demo} />;
  return <><Link href="/" className="back">← Toutes les parcelles</Link>
    <Status error={parcel.error} retry={parcel.retry}>Chargement de la parcelle…</Status></>;
}

export function Workspace({ demo, parcelId }: { demo: boolean; parcelId?: string }) {
  const [viewer, setViewer] = useState<Viewer | null>();
  const [notice, setNotice] = useState('');
  const [signingOut, setSigningOut] = useState(false);
  const [view, setView] = useState<View>(() => {
    const requested = typeof window === 'undefined' ? null : new URLSearchParams(window.location.search).get('view');
    return requested === 'analyses' || requested === 'calendar' || requested === 'admin' ? requested : 'parcels';
  });
  const expire = useCallback(() => {
    setNotice('Votre session a expiré. Connectez-vous de nouveau.');
    setViewer(null);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    request<Viewer>('session', { signal: controller.signal }).then(setViewer, (error) => {
      if (controller.signal.aborted) return;
      if (!(error instanceof RequestError && error.status === 401)) setNotice(errorMessage(error));
      setViewer(null);
    });
    return () => controller.abort();
  }, []);

  async function signOut() {
    setSigningOut(true);
    // A network failure cannot confirm logout; keep the action available.
    try {
      await post<void>('logout', {});
      setNotice('');
      setViewer(null);
    } catch (error) {
      const message = errorMessage(error);
      setNotice(message);
      if (error instanceof RequestError && error.code === 'revocation_unconfirmed') setViewer(null);
    } finally {
      setSigningOut(false);
    }
  }

  if (viewer === undefined) return <main className="shell"><Status>Vérification de la session…</Status></main>;
  if (!viewer) return <Login demo={demo} notice={notice} onLogin={(session) => { setNotice(''); setViewer(session); }} />;
  return <AppShell viewer={viewer} view={view} parcelId={parcelId} onView={setView} onSignOut={signOut} signingOut={signingOut}>
    {viewer.demo && <p className="demo-tag">Démonstration · Données simulées</p>}
    {notice && <Status error={notice} />}
    {parcelId ? <ParcelScreen id={parcelId} onExpire={expire} viewerId={viewer.identity.id} demo={viewer.demo} />
      : view === 'admin' ? viewer.identity.roles.includes('ADMIN')
        ? <AdminManagement viewer={viewer} onUpdate={setViewer} onExpire={expire} onPasswordChanged={() => {
          setNotice('Votre mot de passe a été modifié. Connectez-vous avec le nouveau mot de passe.'); setViewer(null);
        }} />
        : <Status error="Cet espace est réservé aux administrateurs." />
      : <Dashboard onExpire={expire} view={view} />}
  </AppShell>;
}
