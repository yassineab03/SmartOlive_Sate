'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react';
import type { History, Parcel, ParcelPage, Role, Viewer } from '../lib/contracts';
import { post, request, RequestError } from '../lib/client';
import ForecastPanel from './forecast-panel';
import { monthlySeries } from '../lib/ndvi';

const ParcelMap = dynamic(() => import('./parcel-map'), {
  ssr: false, loading: () => <p className="status">Chargement de la carte…</p>,
});
const NdviChart = dynamic(() => import('./ndvi-chart'), {
  ssr: false, loading: () => <p className="status">Chargement de la courbe…</p>,
});
const roleLabels: Record<Role, string> = { ADMIN: 'Administrateur', AGRONOMIST: 'Agronome', FARMER: 'Exploitant' };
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

function Dashboard({ onExpire }: { onExpire: () => void }) {
  const [page, setPage] = useState(0);
  const router = useRouter();
  const openParcel = useCallback((id: string) => router.push(`/parcelles/${id}`), [router]);
  const listing = useResource<ParcelPage>(`parcels?page=${page}&size=20`, onExpire);
  const parcels = listing.data?.items;
  return <>
    <div className="page-title"><h1>Mes parcelles</h1>
      <p>Explorez vos parcelles et consultez leur historique de végétation.</p></div>
    {listing.error ? <Status error={listing.error} retry={listing.retry} /> : !parcels ? <Status>Chargement des parcelles…</Status>
      : !parcels.length ? <Status>Aucune parcelle accessible pour ce compte.</Status>
      : <div className="dashboard-grid">
        <section className="surface parcel-list" aria-labelledby="parcel-list-title">
          <div className="section-heading"><h2 id="parcel-list-title">Liste des parcelles</h2>
            <span className="count">{listing.data?.totalElements}</span></div>
          <ul>{parcels.map((parcel) => <li key={parcel.id}>
            <Link className="parcel-link" href={`/parcelles/${parcel.id}`}>
              <span className="parcel-icon" aria-hidden="true">⌑</span>
              <span><strong>{parcel.name}</strong><small>{[parcel.region, area(parcel.areaHa)].filter(Boolean).join(' · ')}</small></span>
              <span aria-hidden="true" className="arrow">›</span>
            </Link>
          </li>)}</ul>
          {(listing.data?.totalPages ?? 0) > 1 && <nav className="pagination" aria-label="Pages de parcelles">
            <button className="button secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Précédent</button>
            <span>{page + 1} / {listing.data?.totalPages}</span>
            <button className="button secondary" disabled={page + 1 >= listing.data!.totalPages}
              onClick={() => setPage(page + 1)}>Suivant</button>
          </nav>}
        </section>
        <section className="surface map-panel" aria-label="Carte des parcelles">
          <div className="section-heading"><h2>Carte des parcelles</h2><span className="map-legend">Limites des parcelles</span></div>
          <ParcelMap parcels={parcels} onPick={openParcel} />
        </section>
      </div>}
  </>;
}

function Observations({ parcelId, year, onExpire }: { parcelId: string; year: number; onExpire: () => void }) {
  const history = useResource<History>(`parcels/${parcelId}/observations?year=${year}`, onExpire);
  if (history.error) return <Status error={history.error} retry={history.retry} />;
  if (!history.data) return <Status>Chargement des observations…</Status>;
  const points = monthlySeries(history.data);
  if (points.every((point) => point.ndvi === null)) return <Status>Aucune observation NDVI disponible pour {year}.</Status>;
  return <>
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
  return <>
    <header className="topbar"><div className="shell header-inner">
      <Brand />
      <div className="account">
        <div className="account-copy"><strong>{viewer.identity.displayName}</strong>
          <small>{viewer.identity.roles.map((role) => roleLabels[role]).join(' · ')}</small></div>
        <button className="button secondary" onClick={signOut} disabled={signingOut}>
          {signingOut ? 'Déconnexion…' : 'Se déconnecter'}
        </button>
      </div>
    </div></header>
    <main className="shell content">
      {viewer.demo && <p className="demo-tag">Démonstration · Données simulées</p>}
      {notice && <Status error={notice} />}
      {parcelId ? <ParcelScreen id={parcelId} onExpire={expire} viewerId={viewer.identity.id} demo={viewer.demo} /> : <Dashboard onExpire={expire} />}
    </main>
  </>;
}
