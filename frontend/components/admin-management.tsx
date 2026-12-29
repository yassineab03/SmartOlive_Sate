'use client';

import { useEffect, useState, type FormEvent } from 'react';
import type { AdminUser, AdminUserPage, Identity, ParcelSummary, ParcelSummaryPage, Role, Viewer } from '../lib/contracts';
import { post, request, RequestError } from '../lib/client';
import AdminAccount from './admin-account';

const roles: Record<Role, string> = { ADMIN: 'Administrateur', FARMER: 'Exploitant', AGRONOMIST: 'Agronome' };
const messageOf = (error: unknown) => error instanceof Error ? error.message : 'La demande n’a pas pu être enregistrée.';

function usePage<T>(path: string, version: number, onExpire: () => void) {
  const [retry, setRetry] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: T; error?: string }>();
  const key = `${path}:${version}:${retry}`;
  useEffect(() => {
    const controller = new AbortController();
    request<T>(path, { signal: controller.signal }).then(data => setResult({ key, data }), error => {
      if (controller.signal.aborted) return;
      if (error instanceof RequestError && error.status === 401) onExpire();
      setResult({ key, error: messageOf(error) });
    });
    return () => controller.abort();
  }, [path, key, onExpire]);
  return { ...(result?.key === key ? result : {}), retry: () => setRetry(value => value + 1) };
}
function Loading({ error, retry }: { error?: string; retry: () => void }) {
  return error ? <div className="admin-feedback" role="alert"><p>{error}</p><button type="button" className="button secondary" onClick={retry}>Réessayer</button></div>
    : <p className="admin-feedback" role="status">Chargement…</p>;
}
function Pagination({ data, onPage, label }: { data: { page: number; totalPages: number; totalElements: number }; onPage: (page: number) => void; label: string }) {
  return <nav className="pagination admin-pagination" aria-label={label}>
    <button type="button" className="button secondary" disabled={data.page === 0} onClick={() => onPage(data.page - 1)}>Précédent</button>
    <span>{data.totalElements} résultat{data.totalElements > 1 ? 's' : ''} · Page {data.page + 1} / {Math.max(1, data.totalPages)}</span>
    <button type="button" className="button secondary" disabled={data.page + 1 >= data.totalPages} onClick={() => onPage(data.page + 1)}>Suivant</button>
  </nav>;
}

function Users({ onManage, onCreated, onExpire, version }: { onManage: (user: AdminUser) => void; onCreated: (user: AdminUser) => void; onExpire: () => void; version: number }) {
  const [search, setSearch] = useState('');
  const [q, setQ] = useState('');
  const [role, setRole] = useState('');
  const [page, setPage] = useState(0);
  const users = usePage<AdminUserPage>(`admin/users?${new URLSearchParams({ page: String(page), size: '10', q, ...(role ? { role } : {}) })}`, version, onExpire);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [newRole, setNewRole] = useState<Role>('FARMER');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  async function create(event: FormEvent) {
    event.preventDefault(); if (pending) return;
    setPending(true); setError('');
    try {
      const created = await post<Identity>('admin/users', { displayName: name.trim(), email: email.trim(), password, role: newRole });
      setPassword('');
      onCreated({ id: created.id, email: created.email, displayName: created.displayName, role: newRole, enabled: true });
    } catch (failure) {
      if (failure instanceof RequestError && failure.status === 401) onExpire();
      setError(messageOf(failure));
    } finally { setPending(false); }
  }
  return <div className="admin-users-grid">
    <section className="surface" aria-labelledby="users-title">
      <div className="section-heading"><div><h2 id="users-title">Comptes utilisateurs</h2><p>Recherchez un compte pour gérer ses parcelles.</p></div></div>
      <form className="admin-filters" onSubmit={event => { event.preventDefault(); setPage(0); setQ(search.trim()); }}>
        <label>Nom ou email<input value={search} onChange={event => setSearch(event.target.value)} maxLength={100} type="search" /></label>
        <label>Filtrer par rôle<select value={role} onChange={event => { setRole(event.target.value); setPage(0); }}><option value="">Tous les rôles</option>{Object.entries(roles).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <button type="submit" className="button secondary">Rechercher un compte</button>
      </form>
      {!users.data ? <Loading error={users.error} retry={users.retry} /> : <>
        <div className="admin-table-wrap"><table className="admin-user-table"><caption className="sr-only">Liste des comptes utilisateurs</caption><thead><tr><th>Utilisateur</th><th>Rôle</th><th>État</th><th>Action</th></tr></thead>
          <tbody>{users.data.items.map(user => <tr key={user.id}><td><strong>{user.displayName}</strong><small>{user.email}</small></td><td><span className="admin-role">{roles[user.role]}</span></td><td>{user.enabled ? 'Actif' : 'Inactif'}</td><td>
            {user.role === 'ADMIN' ? <small>Accès global</small> : <button type="button" className="button secondary" onClick={() => onManage(user)} aria-label={`Gérer les parcelles de ${user.displayName}`}>Gérer les parcelles</button>}
          </td></tr>)}</tbody></table></div>
        {!users.data.items.length && <p className="admin-feedback">Aucun compte ne correspond à votre recherche.</p>}
        <Pagination data={users.data} onPage={setPage} label="Pagination des utilisateurs" />
      </>}
    </section>
    <section className="surface" aria-labelledby="create-user-title"><div className="section-heading"><div><h2 id="create-user-title">Créer un utilisateur</h2><p>Le compte sera actif dès sa création.</p></div></div>
      <form className="settings-form" onSubmit={create}>
        {error && <p className="form-alert" role="alert">{error}</p>}
        <label>Nom du nouvel utilisateur<input value={name} onChange={event => setName(event.target.value)} required maxLength={100} autoComplete="off" /></label>
        <label>Email du nouvel utilisateur<input value={email} onChange={event => setEmail(event.target.value)} required type="email" maxLength={254} autoComplete="off" /></label>
        <label>Mot de passe initial<input value={password} onChange={event => setPassword(event.target.value)} required type="password" minLength={12} maxLength={128} autoComplete="new-password" aria-describedby="new-user-password-policy" /></label>
        <p className="settings-hint" id="new-user-password-policy">12 à 128 caractères. Communiquez ce mot de passe à l’utilisateur par un canal privé.</p>
        <label>Rôle du nouvel utilisateur<select value={newRole} onChange={event => setNewRole(event.target.value as Role)}>{Object.entries(roles).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <button type="submit" className="button primary" disabled={pending || !name.trim()}>{pending ? 'Création…' : 'Créer le compte'}</button>
      </form>
    </section>
  </div>;
}

function ParcelAccess({ user, onChooseUser, onExpire }: { user: AdminUser; onChooseUser: () => void; onExpire: () => void }) {
  const [search, setSearch] = useState('');
  const [q, setQ] = useState('');
  const [page, setPage] = useState(0);
  const [assignedPage, setAssignedPage] = useState(0);
  const [version, setVersion] = useState(0);
  const [pending, setPending] = useState(false);
  const [confirm, setConfirm] = useState<ParcelSummary | null>(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const assigned = usePage<ParcelSummaryPage>(`admin/parcels?${new URLSearchParams({ assignedTo: user.id, page: String(assignedPage), size: '10' })}`, version, onExpire);
  const available = usePage<ParcelSummaryPage>(`admin/parcels?${new URLSearchParams({ q, page: String(page), size: '10' })}`, 0, onExpire);
  async function change(parcel: ParcelSummary, method: 'PUT' | 'DELETE') {
    if (pending) return;
    setPending(true); setMessage(''); setError('');
    try {
      await request<void>(`admin/parcels/${parcel.id}/access/${user.id}`, { method, headers: { 'Content-Type': 'application/json' }, body: '{}' });
      setConfirm(null); setAssignedPage(0); setVersion(value => value + 1);
      setMessage(method === 'PUT' ? `Accès accordé à ${parcel.name}.` : `Accès retiré pour ${parcel.name}.`);
    } catch (failure) {
      if (failure instanceof RequestError && failure.status === 401) onExpire();
      setError(messageOf(failure));
    } finally { setPending(false); }
  }
  return <>
    <div className="admin-selected-user"><div><strong>{user.displayName}</strong><span>{user.email} · {roles[user.role]}</span></div><button type="button" className="button secondary" onClick={onChooseUser}>Changer d’utilisateur</button></div>
    {!user.enabled && <p className="admin-feedback">Ce compte est inactif. Vous pouvez retirer ses accès, mais pas lui affecter de nouvelles parcelles.</p>}
    {message && <p className="account-success" role="status">{message}</p>}
    {error && <p className="form-alert" role="alert">{error}</p>}
    {confirm && <div className="admin-confirm" role="group" aria-labelledby="revoke-title"><h2 id="revoke-title">Retirer l’accès à cette parcelle ?</h2><p>{user.displayName} ne pourra plus consulter <strong>{confirm.name}</strong>, son historique ou ses prévisions après le retrait.</p><div><button type="button" className="button danger" disabled={pending} onClick={() => change(confirm, 'DELETE')}>Confirmer le retrait</button><button type="button" className="button secondary" disabled={pending} onClick={() => setConfirm(null)}>Annuler</button></div></div>}
    <div className="admin-access-grid">
      <section className="surface" aria-labelledby="assigned-title"><div className="section-heading"><div><h2 id="assigned-title">Parcelles affectées</h2><p>Les accès actuellement attribués à ce compte.</p></div></div>
        {!assigned.data ? <Loading error={assigned.error} retry={assigned.retry} /> : <>
          <div className="admin-table-wrap"><table><caption className="sr-only">Parcelles affectées à {user.displayName}</caption><thead><tr><th>Parcelle</th><th>Action</th></tr></thead><tbody>{assigned.data.items.map(parcel => <tr key={parcel.id}><td><strong>{parcel.name}</strong><small>{parcel.region}</small></td><td><button type="button" className="button secondary" disabled={pending} onClick={() => setConfirm(parcel)} aria-label={`Retirer l’accès à ${parcel.name}`}>Retirer l’accès</button></td></tr>)}</tbody></table></div>
          {!assigned.data.items.length && <p className="admin-feedback">Aucune parcelle affectée à ce compte.</p>}
          <Pagination data={assigned.data} onPage={setAssignedPage} label="Pagination des parcelles affectées" />
        </>}
      </section>
      <section className="surface" aria-labelledby="available-title"><div className="section-heading"><div><h2 id="available-title">Ajouter une parcelle</h2><p>Recherche dans toutes les parcelles finalisées.</p></div></div>
        <form className="admin-filters" onSubmit={event => { event.preventDefault(); setQ(search.trim()); setPage(0); }}><label>Nom, identifiant ou région<input value={search} onChange={event => setSearch(event.target.value)} type="search" maxLength={100} /></label><button type="submit" className="button secondary">Rechercher une parcelle</button></form>
        {!available.data ? <Loading error={available.error} retry={available.retry} /> : <>
          <div className="admin-table-wrap"><table><caption className="sr-only">Parcelles disponibles pour affectation</caption><thead><tr><th>Parcelle</th><th>Action</th></tr></thead><tbody>{available.data.items.map(parcel => {
            const granted = assigned.data?.items.some(item => item.id === parcel.id);
            return <tr key={parcel.id}><td><strong>{parcel.name}</strong><small>{parcel.region}</small></td><td><button type="button" className="button secondary" disabled={pending || granted || !assigned.data || !user.enabled} onClick={() => change(parcel, 'PUT')} aria-label={`Affecter ${parcel.name}`}>{granted ? 'Déjà affectée' : 'Affecter'}</button></td></tr>;
          })}</tbody></table></div>
          {!available.data.items.length && <p className="admin-feedback">Aucune parcelle ne correspond à votre recherche.</p>}
          <Pagination data={available.data} onPage={setPage} label="Pagination des parcelles disponibles" />
        </>}
      </section>
    </div>
  </>;
}

export default function AdminManagement(props: { viewer: Viewer; onUpdate: (viewer: Viewer) => void; onExpire: () => void; onPasswordChanged: () => void }) {
  const [tab, setTab] = useState<'users' | 'access' | 'account'>('users');
  const [selected, setSelected] = useState<AdminUser | null>(null);
  const [notice, setNotice] = useState('');
  const [userVersion, setUserVersion] = useState(0);
  function manage(user: AdminUser) { setSelected(user); setNotice(''); setTab('access'); }
  return <>
    <div className="welcome"><div><p className="eyebrow">ADMINISTRATION</p><h1>Votre espace administrateur</h1><p>Gérez les utilisateurs, leurs parcelles et votre compte.</p></div></div>
    <nav className="admin-tabs" aria-label="Sections de l’administration">{([['users', 'Utilisateurs'], ['access', 'Accès aux parcelles'], ['account', 'Mon compte']] as const).map(([key, label]) => <button type="button" key={key} className={`button ${tab === key ? 'primary' : 'secondary'}`} aria-current={tab === key ? 'page' : undefined} onClick={() => { setTab(key); setNotice(''); }}>{label}</button>)}</nav>
    {notice && <p className="account-success" role="status">{notice}</p>}
    {props.viewer.demo && tab !== 'account' ? <p className="admin-feedback">La gestion des utilisateurs nécessite une connexion aux services réels.</p>
      : tab === 'users' ? <Users version={userVersion} onManage={manage} onCreated={user => { setSelected(user.role === 'ADMIN' ? null : user); setUserVersion(value => value + 1); setNotice(`Le compte ${user.email} a été créé.`); setTab(user.role === 'ADMIN' ? 'users' : 'access'); }} onExpire={props.onExpire} />
      : tab === 'access' ? selected ? <ParcelAccess key={selected.id} user={selected} onChooseUser={() => { setTab('users'); setNotice(''); }} onExpire={props.onExpire} />
        : <div className="surface admin-feedback"><p>Sélectionnez un exploitant ou un agronome dans la liste des utilisateurs pour gérer ses parcelles.</p><button type="button" className="button primary" onClick={() => setTab('users')}>Choisir un utilisateur</button></div>
      : <AdminAccount {...props} />}
  </>;
}
