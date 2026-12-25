'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { Forecast, ForecastPage, Parcel } from '../lib/contracts';
import { post, request, RequestError } from '../lib/client';

const number = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 4 });
const date = (value: string) => new Date(value).toLocaleString('fr-FR');
type Pending = { requestId: string; targetMonth: string };

export default function ForecastPanel({ parcel, viewerId, demo, onExpire }: {
  parcel: Parcel; viewerId: string; demo: boolean; onExpire: () => void;
}) {
  const maxMonth = new Date().toISOString().slice(0, 7);
  const defaultMonth = `${Math.max(...parcel.availableYears, 2001)}-02`;
  const [target, setTarget] = useState(defaultMonth > maxMonth ? maxMonth : defaultMonth);
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<Forecast>();
  const [page, setPage] = useState(0);
  const [revision, setRevision] = useState(0);
  const [listing, setListing] = useState<{ key: string; data?: ForecastPage; error?: string }>();
  const storageKey = `olivesmart:forecast:${viewerId}:${parcel.id}`;
  const pending = useRef<Pending | null>(null);
  const base = `parcels/${parcel.id}/forecasts`;
  const listKey = `${base}:${page}:${revision}`;

  useEffect(() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem(storageKey) ?? 'null');
      if (saved && typeof saved.targetMonth === 'string' && typeof saved.requestId === 'string' &&
          /^20[0-9]{2}-(0[1-9]|1[0-2])$/.test(saved.targetMonth) &&
          saved.targetMonth >= '2001-01' && saved.targetMonth <= maxMonth &&
          /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(saved.requestId)) {
        pending.current = saved;
        // Restore browser-only pending state after hydration, including its selected month.
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setTarget(saved.targetMonth);
      }
    } catch { /* Browser storage may be disabled or contain an invalid saved value. */ }
  }, [storageKey, maxMonth]);

  function failure(value: unknown) {
    if (value instanceof RequestError && value.status === 401) onExpire();
    return value instanceof Error ? value.message : 'La prévision n’a pas pu être chargée.';
  }

  useEffect(() => {
    const abort = new AbortController();
    request<ForecastPage>(`${base}?page=${page}&size=5`, { signal: abort.signal }).then(
      (data) => setListing({ key: listKey, data }),
      (value) => {
        if (abort.signal.aborted) return;
        if (value instanceof RequestError && value.status === 401) onExpire();
        if (value instanceof RequestError && [403, 404].includes(value.status)) setSelected(undefined);
        setListing({ key: listKey, error: value instanceof Error ? value.message : 'Historique indisponible.' });
      },
    );
    return () => abort.abort();
  }, [base, page, listKey, onExpire]);

  function remember(value: Pending | null) {
    pending.current = value;
    try {
      if (value) sessionStorage.setItem(storageKey, JSON.stringify(value));
      else sessionStorage.removeItem(storageKey);
    } catch { /* An in-memory retry remains possible if browser storage is disabled. */ }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (lock.current) return;
    lock.current = true; setBusy(true); setError('');
    setSelected(undefined);
    try {
      let previous = pending.current;
      if (!previous) {
        try { previous = JSON.parse(sessionStorage.getItem(storageKey) ?? 'null'); } catch { previous = null; }
      }
      const validId = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
      const task = previous?.targetMonth === target && validId.test(previous.requestId)
        ? previous : { requestId: crypto.randomUUID(), targetMonth: target };
      remember(task);
      const result = await post<Forecast>(base, task);
      setSelected(result); remember(null); setPage(0); setRevision((v) => v + 1);
    } catch (value) {
      // Preserve this logical request after an uncertain transport/server outcome.
      setError(failure(value));
    } finally { lock.current = false; setBusy(false); }
  }

  async function open(id: string) {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError(''); setSelected(undefined);
    try { setSelected(await request<Forecast>(`${base}/${id}`)); }
    catch (value) { setError(failure(value)); }
    finally { lock.current = false; setBusy(false); }
  }

  const history = listing?.key === listKey ? listing : undefined;
  return <section className="surface forecast-panel" aria-labelledby="forecast-title">
    <div className="section-heading"><div><h2 id="forecast-title">Prévisions NDVI</h2>
      <p>Un mois cible, à partir des six mois précédents acceptés.</p></div>
      <span className="forecast-badge">Prévision à un mois</span></div>
    <div className="forecast-content">
      {demo && <p className="demo-tag">Prévisions fictives de démonstration · Aucun modèle scientifique exécuté</p>}
      <form className="forecast-form" onSubmit={submit}>
        <label htmlFor="forecast-month">Mois cible<input id="forecast-month" type="month" required min="2001-01"
          max={maxMonth} value={target} disabled={busy} onChange={(event) => {
            setTarget(event.target.value); remember(null); setSelected(undefined); setError('');
          }} /></label>
        <button className="button primary" disabled={busy || !target}>
          {busy ? 'Traitement…' : 'Calculer la prévision'}</button>
        <button className="button secondary" type="button" disabled={busy} onClick={() => {
          remember(null); setSelected(undefined); setError('');
        }}>Préparer un nouveau calcul</button>
      </form>
      <p className="forecast-help">Après une erreur réseau, relancez le calcul pour reprendre la même demande.
        Un nouveau calcul explicite conserve une nouvelle version dans l’historique.</p>
      {error && <p className="status error" role="alert">{error}</p>}
      {busy && <p className="status" role="status">Demande en cours pour {target}…</p>}
      {selected && <article className="forecast-result" aria-label="Résultat de la prévision">
        <div className="forecast-result-head"><div><p>NDVI prévu · {selected.targetMonth}</p>
          <strong className="forecast-value" data-testid="predicted-ndvi">{number.format(selected.predictedNdvi)}</strong></div>
          <span className="forecast-badge">{demo ? 'Résultat fictif' : 'Résultat enregistré'}</span></div>
        <dl className="forecast-meta"><div><dt>Calculé le</dt><dd>{date(selected.createdAt)}</dd></div>
          <div><dt>Modèle</dt><dd>{selected.modelVersion}</dd></div>
          <div><dt>Prétraitement</dt><dd>{selected.preprocessingVersion}</dd></div></dl>
        <p className="forecast-help">Une prévision de végétation ne constitue pas un diagnostic de maladie ou de stress hydrique.
          Aucun intervalle de confiance calibré n’est disponible.</p>
        <details className="forecast-details"><summary>Voir les six mois d’entrée et les avertissements</summary>
          <div className="forecast-table-wrap"><table><thead><tr><th>Mois observé</th><th>NDVI observé</th><th>SAVI</th><th>Rouge</th><th>NIR</th></tr></thead>
            <tbody>{selected.inputObservations.map((o) => <tr key={o.month}><th scope="row">{o.month}</th>
              <td>{number.format(o.ndvi)}</td><td>{number.format(o.savi)}</td><td>{number.format(o.red)}</td><td>{number.format(o.nir)}</td></tr>)}</tbody></table></div>
          <p className="forecast-help">Le résultat prédit est distinct de ces observations ; les mois absents ne sont pas interpolés.</p>
          <ul className="forecast-warnings">{selected.warnings.map((warning, i) => <li key={i}>{warning}</li>)}</ul>
        </details>
      </article>}
      <div className="section-heading forecast-history-heading"><h3>Historique des prévisions</h3>
        <button type="button" className="button secondary" disabled={busy} onClick={() => setRevision((v) => v + 1)}>Actualiser l’historique</button></div>
      {history?.error ? <p className="status error" role="alert">{history.error}</p>
        : !history?.data ? <p className="status" role="status">Chargement des prévisions enregistrées…</p>
        : !history.data.items.length ? <p className="status">Aucune prévision enregistrée pour cette parcelle.</p>
        : <><ul className="forecast-history">{history.data.items.map((item) => <li key={item.id}>
          <div><strong>{item.targetMonth} · NDVI prévu {number.format(item.predictedNdvi)}</strong><small>{date(item.createdAt)}</small></div>
          <button type="button" className="button secondary" disabled={busy} onClick={() => open(item.id)}
            aria-label={`Consulter la prévision ${item.targetMonth} du ${date(item.createdAt)}`}>Consulter</button></li>)}</ul>
          {history.data.totalPages > 1 && <nav className="pagination" aria-label="Pages de prévisions">
            <button type="button" className="button secondary" disabled={busy || page === 0} onClick={() => setPage((v) => v - 1)}>Prévisions précédentes</button>
            <span>{page + 1} / {history.data.totalPages}</span>
            <button type="button" className="button secondary" disabled={busy || page + 1 >= history.data.totalPages}
              onClick={() => setPage((v) => v + 1)}>Prévisions suivantes</button></nav>}</>}
    </div>
  </section>;
}
