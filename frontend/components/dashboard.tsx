'use client';

import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import type { History, ParcelPage, Observation } from '../lib/contracts';
import { request, RequestError } from '../lib/client';
import { Icon } from './icon';

const ParcelMap = dynamic(() => import('./parcel-map'), { ssr: false, loading: () => <p className="status">Chargement de la carte…</p> });
const number = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 });
export type View = 'parcels' | 'analyses' | 'calendar' | 'admin';
type Snapshot = { data: ParcelPage; observations: Record<string, Observation[]>; failures: number };

export default function Dashboard({ onExpire, view }: { onExpire: () => void; view: View }) {
  const router = useRouter();
  const [page, setPage] = useState(0);
  const [query, setQuery] = useState('');
  const [region, setRegion] = useState('');
  const [snapshot, setSnapshot] = useState<Snapshot>();
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [selected, setSelected] = useState<string>();
  useEffect(() => {
    const controller = new AbortController();
    request<ParcelPage>(`parcels?page=${page}&size=20`, { signal: controller.signal }).then(async data => {
      const observations: Record<string, Observation[]> = {};
      let failures = 0;
      // Bounded concurrency: only the visible page, with four history requests at a time.
      for (let offset = 0; offset < data.items.length; offset += 4) {
        await Promise.all(data.items.slice(offset, offset + 4).map(async parcel => {
          const year = Math.max(...parcel.availableYears);
          if (!Number.isFinite(year)) { observations[parcel.id] = []; return; }
          try {
            const history = await request<History>(`parcels/${parcel.id}/observations?year=${year}`, { signal: controller.signal });
            observations[parcel.id] = history.items.filter(o => o.accepted && o.ndvi !== null).sort((a, b) => a.month.localeCompare(b.month));
          } catch (failure) {
            if (failure instanceof RequestError && failure.status === 401) throw failure;
            failures++;
          }
        }));
      }
      if (!controller.signal.aborted) { setSnapshot({ data, observations, failures }); setError(''); }
    }).catch(failure => {
      if (controller.signal.aborted) return;
      if (failure instanceof RequestError && failure.status === 401) onExpire();
      setError(failure instanceof Error ? failure.message : 'Chargement impossible.');
    });
    return () => controller.abort();
  }, [page, attempt, onExpire]);

  const changePage = (value: number) => { setSnapshot(undefined); setError(''); setPage(value); };
  const parcels = snapshot?.data.items ?? [];
  const visible = parcels.filter(p => (!region || p.region === region) && `${p.name} ${p.region}`.toLocaleLowerCase('fr').includes(query.toLocaleLowerCase('fr')));
  const latestMonth = Object.values(snapshot?.observations ?? {}).flat().map(o => o.month).sort().at(-1);
  const rows = parcels.map(parcel => {
    const observations = snapshot?.observations[parcel.id] ?? [];
    const last = observations.at(-1);
    const previousMonth = last ? new Date(`${last.month}-01T00:00:00Z`) : undefined;
    if (previousMonth) previousMonth.setUTCMonth(previousMonth.getUTCMonth() - 1);
    const previous = observations.find(o => o.month === previousMonth?.toISOString().slice(0, 7));
    return { parcel, last, delta: last?.ndvi != null && previous?.ndvi != null ? last.ndvi - previous.ndvi : null };
  });
  const current = rows.filter(row => row.last && row.last.month === latestMonth && row.last.ndvi !== null);
  const mean = current.length ? current.reduce((sum, row) => sum + row.last!.ndvi!, 0) / current.length : null;
  const completeArea = parcels.length > 0 && parcels.every(p => p.areaHa !== null);
  const totalArea = completeArea ? parcels.reduce((sum, p) => sum + p.areaHa!, 0) : null;
  const monthLabel = latestMonth ? new Date(`${latestMonth}-01T00:00:00Z`).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric', timeZone: 'UTC' }) : 'Non disponible';
  const title = view === 'analyses' ? 'Comprendre vos oliveraies' : view === 'calendar' ? 'Votre calendrier satellite' : 'Vos oliveraies, en un regard';
  function exportCsv() {
    const cell = (value: unknown) => '"' + String(value ?? '').replace(/^[=+@\-]/, "'$&").replaceAll('"', '""') + '"';
    const content = [['Parcelle', 'Région', 'Surface (ha)', 'Mois observé', 'NDVI'], ...rows.map(r => [r.parcel.name, r.parcel.region, r.parcel.areaHa, r.last?.month, r.last?.ndvi])].map(row => row.map(cell).join(';')).join('\r\n');
    const url = URL.createObjectURL(new Blob(['\ufeff' + content], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a'); link.href = url; link.download = 'olivesmart-parcelles-page.csv'; link.click(); URL.revokeObjectURL(url);
  }
  return <>
    <div className="welcome"><div><p className="eyebrow">ESPACE AGRICOLE <span>·</span> SUIVI SATELLITAIRE</p><h1>{title}</h1><p>Retrouvez vos parcelles, leur végétation et les observations au fil des mois.</p></div>
      <button className="button secondary export" disabled={!snapshot || !parcels.length} onClick={exportCsv}><Icon name="download" /> Exporter cette page</button></div>
    {error ? <div className="status error" role="alert">{error} <button className="button secondary" onClick={() => setAttempt(a => a + 1)}>Réessayer</button></div> : !snapshot ? <p className="status" role="status">Chargement des parcelles et de leurs observations…</p> : !parcels.length ? <p className="status">Aucune parcelle accessible pour ce compte.</p> : <>
      <div className="metric-grid">
        <Metric label="Parcelles suivies" value={number.format(snapshot.data.totalElements)} unit="parcelles" note="Accessibles à votre compte" icon="pin" />
        <Metric label="Surface des parcelles affichées" value={totalArea === null ? '—' : number.format(totalArea)} unit="ha" note={`${parcels.length} parcelles sur cette page${completeArea ? '' : ' · surfaces incomplètes'}`} icon="parcels" />
        <Metric label="NDVI moyen observé" value={mean === null ? '—' : number.format(mean)} note={`${monthLabel} · ${current.length} parcelles de cette page`} icon="leaf" />
        <Metric label="Dernier mois observé" value={latestMonth?.slice(0, 4) ?? '—'} unit={latestMonth ? monthLabel.split(' ')[0] : ''} note="Sur cette page · prochain passage non disponible" icon="calendar" accent />
      </div>
      {snapshot.failures > 0 && <p className="data-note" role="status">Historique indisponible pour {snapshot.failures} parcelle(s). Les indicateurs portent sur les observations reçues. <button className="text-button" onClick={() => setAttempt(a => a + 1)}>Réessayer</button></p>}
      {view === 'parcels' ? <div className="dashboard-grid">
        <section className="surface parcel-list" aria-labelledby="parcel-list-title"><div className="section-heading"><div><h2 id="parcel-list-title">Mes parcelles</h2><p>Vos terres, d’un seul regard</p></div><span className="count">{snapshot.data.totalElements}</span></div>
          <label className="search-field"><Icon name="search" /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Nom ou région…" aria-label="Rechercher sur cette page" /></label>
          <ul>{visible.map(parcel => {
            const last = rows.find(row => row.parcel.id === parcel.id)?.last;
            return <li key={parcel.id} className={selected === parcel.id ? 'is-selected' : ''}><Link className="parcel-link" href={`/parcelles/${parcel.id}`}><span className="parcel-icon"><Icon name="leaf" /></span><span className="parcel-copy"><strong>{parcel.name}</strong><small>{parcel.region || 'Région non renseignée'} · {parcel.areaHa === null ? 'Surface inconnue' : `${number.format(parcel.areaHa)} ha`}</small></span><span className="parcel-ndvi"><strong>{last?.ndvi == null ? '—' : number.format(last.ndvi)}</strong><small>{last?.month ?? 'Sans mesure'}</small></span></Link><button className="locate" aria-label={`Localiser ${parcel.name} sur la carte`} aria-pressed={selected === parcel.id} onClick={() => setSelected(parcel.id)}><Icon name="pin" /></button></li>;
          })}</ul>{!visible.length && <p className="status">Aucune parcelle correspondante sur cette page.</p>}
          <nav className="pagination" aria-label="Pages de parcelles"><button className="button secondary" disabled={page === 0} onClick={() => changePage(page - 1)}>Précédent</button><span>{page + 1} / {snapshot.data.totalPages}</span><button className="button secondary" disabled={page + 1 >= snapshot.data.totalPages} onClick={() => changePage(page + 1)}>Suivant</button></nav>
        </section>
        <section className="surface map-panel" aria-label="Carte des parcelles"><div className="section-heading"><div><h2>Vue des parcelles</h2><p>Contours géographiques · Maroc</p></div><label className="region-filter"><span className="sr-only">Région sur cette page</span><select value={region} onChange={e => setRegion(e.target.value)}><option value="">Toutes les régions</option>{[...new Set(parcels.map(p => p.region))].filter(Boolean).map(r => <option key={r}>{r}</option>)}</select></label></div><ParcelMap parcels={visible} selectedId={selected} onPick={id => router.push(`/parcelles/${id}`)} /><div className="map-footer"><span className="map-legend">Parcelles suivies</span><span>Choisissez un contour pour ouvrir sa fiche <Icon name="arrow" /></span></div></section>
      </div> : view === 'calendar' ? <section className="surface"><div className="section-heading"><div><h2>Observations disponibles</h2><p>Dernière année de chaque parcelle affichée. Aucun passage futur annoncé.</p></div></div><div className="calendar-list">{rows.map(({ parcel }) => <div key={parcel.id}><Link href={`/parcelles/${parcel.id}`}>{parcel.name}</Link><p className="calendar-year">{parcel.availableYears.length ? `Année ${Math.max(...parcel.availableYears)}` : 'Sans historique'}</p><div className="month-chips">{Array.from({ length: 12 }, (_, i) => { const year = Math.max(...parcel.availableYears); const month = `${year}-${String(i + 1).padStart(2, '0')}`; const observation = snapshot.observations[parcel.id]?.find(o => o.month === month); return <span key={i} className={observation ? 'has-observation' : ''} title={`${Number.isFinite(year) ? year : 'Année inconnue'} · ${observation ? `NDVI ${number.format(observation.ndvi!)}` : 'Pas de mesure disponible'}`}>{['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sept', 'Oct', 'Nov', 'Déc'][i]}<small>{observation ? number.format(observation.ndvi!) : '—'}</small></span>; })}</div></div>)}</div></section> : <section className="surface"><div className="section-heading"><div><h2>Variations mensuelles du NDVI</h2><p>Derniers mois consécutifs disponibles · parcelles de cette page</p></div></div><Activity rows={rows} /></section>}
      {view !== 'parcels' && snapshot.data.totalPages > 1 && <nav className="pagination view-pagination" aria-label="Pages de parcelles"><button className="button secondary" disabled={page === 0} onClick={() => changePage(page - 1)}>Précédent</button><span>{page + 1} / {snapshot.data.totalPages}</span><button className="button secondary" disabled={page + 1 >= snapshot.data.totalPages} onClick={() => changePage(page + 1)}>Suivant</button></nav>}
      {view !== 'analyses' && <section className="surface activity"><div className="section-heading"><div><h2>À surveiller</h2><p>Variations entre les deux derniers mois consécutifs disponibles, sur cette page</p></div></div><Activity rows={rows.filter(r => r.delta !== null).sort((a, b) => Math.abs(b.delta!) - Math.abs(a.delta!)).slice(0, 3)} /></section>}
      <p className="data-note">Le NDVI décrit la végétation. Une variation ne constitue pas un diagnostic de stress hydrique. Les données affichées sont historiques.</p>
    </>}
  </>;
}
function Metric({ label, value, unit, note, icon, accent }: { label: string; value: string; unit?: string; note: string; icon: string; accent?: boolean }) {
  return <section className={`metric${accent ? ' metric-accent' : ''}`}><div><p>{label}</p><span className="metric-icon"><Icon name={icon} /></span></div><p className="metric-value">{value} <small>{unit}</small></p><p className="metric-note">{note}</p></section>;
}
function Activity({ rows }: { rows: { parcel: { id: string; name: string }; delta: number | null; last?: Observation }[] }) {
  return rows.length ? <ul className="activity-list">{rows.map(row => <li key={row.parcel.id}><Link href={`/parcelles/${row.parcel.id}`}><span className={`activity-icon${row.delta !== null && row.delta < 0 ? ' declining' : ''}`}><Icon name="chart" /></span><span><strong>{row.delta === null ? 'Comparaison indisponible' : row.delta < 0 ? 'Végétation en baisse' : row.delta > 0 ? 'Végétation en hausse' : 'Végétation stable'}</strong><small>{row.parcel.name}{row.delta !== null && ` · ${row.delta > 0 ? '+' : ''}${number.format(row.delta)} NDVI`}</small></span><time>{row.last?.month ?? 'Sans mesure'}</time><Icon name="arrow" /></Link></li>)}</ul> : <p className="status">Pas de comparaison mensuelle disponible.</p>;
}
