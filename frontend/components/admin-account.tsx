'use client';

import { useState, type FormEvent } from 'react';
import type { Viewer } from '../lib/contracts';
import { post, RequestError } from '../lib/client';
import { Icon } from './icon';

export default function AdminAccount({ viewer, onUpdate, onExpire, onPasswordChanged }: {
  viewer: Viewer; onUpdate: (viewer: Viewer) => void; onExpire: () => void; onPasswordChanged: () => void;
}) {
  const [name, setName] = useState(viewer.identity.displayName);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [pending, setPending] = useState<'name' | 'password' | null>(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  function failure(value: unknown) {
    if (value instanceof RequestError && value.status === 401) onExpire();
    setError(value instanceof Error ? value.message : 'La modification n’a pas pu être enregistrée.');
  }
  async function saveName(event: FormEvent) {
    event.preventDefault(); if (pending) return;
    setPending('name'); setError(''); setMessage('');
    try {
      const updated = await post<Viewer>('account/profile', { displayName: name.trim() });
      onUpdate(updated); setName(updated.identity.displayName); setMessage('Votre nom d’utilisateur a été enregistré.');
    } catch (value) { failure(value); } finally { setPending(null); }
  }
  async function savePassword(event: FormEvent) {
    event.preventDefault(); if (pending) return;
    setError(''); setMessage('');
    if (newPassword !== confirmation) { setError('Les deux nouveaux mots de passe ne correspondent pas.'); return; }
    setPending('password');
    try {
      await post<void>('account/password', { currentPassword, newPassword });
      setCurrentPassword(''); setNewPassword(''); setConfirmation(''); onPasswordChanged();
    } catch (value) { failure(value); } finally { setPending(null); }
  }
  return <>
    <div className="welcome"><div><p className="eyebrow">MON COMPTE · ADMINISTRATION</p><h1>Votre espace administrateur</h1><p>Personnalisez votre profil et gérez votre mot de passe.</p></div></div>
    {message && <p className="account-success" role="status">{message}</p>}
    {error && <p className="form-alert account-alert" role="alert">{error}</p>}
    <div className="account-settings-grid">
      <section className="surface"><div className="section-heading"><div><h2>Informations du profil</h2><p>Le nom visible dans votre espace OliveSmart.</p></div><span className="metric-icon"><Icon name="profile" /></span></div>
        <form className="settings-form" onSubmit={saveName}>
          <label>Adresse de connexion<input type="email" value={viewer.identity.email} readOnly autoComplete="username" /></label>
          <label>Nom d’utilisateur affiché<input name="displayName" value={name} onChange={e => setName(e.target.value)} required maxLength={100} autoComplete="nickname" /></label>
          <button className="button primary" disabled={!!pending || !name.trim() || name.trim() === viewer.identity.displayName}>{pending === 'name' ? 'Enregistrement…' : 'Enregistrer le nom'}</button>
        </form>
      </section>
      <section className="surface"><div className="section-heading"><div><h2>Changer le mot de passe</h2><p>Confirmez votre mot de passe actuel.</p></div><span className="metric-icon"><Icon name="lock" /></span></div>
        <form className="settings-form" onSubmit={savePassword}>
          <label>Mot de passe actuel<input type="password" value={currentPassword} onChange={e => setCurrentPassword(e.target.value)} required maxLength={128} autoComplete="current-password" /></label>
          <label>Nouveau mot de passe<input type="password" value={newPassword} onChange={e => setNewPassword(e.target.value)} required minLength={12} maxLength={128} autoComplete="new-password" aria-describedby="password-policy" /></label>
          <p className="settings-hint" id="password-policy">12 à 128 caractères. Après modification, reconnectez-vous avec le nouveau mot de passe.</p>
          <label>Confirmer le nouveau mot de passe<input type="password" value={confirmation} onChange={e => setConfirmation(e.target.value)} required minLength={12} maxLength={128} autoComplete="new-password" /></label>
          <button className="button primary" disabled={!!pending}>{pending === 'password' ? 'Modification…' : 'Modifier le mot de passe'}</button>
        </form>
      </section>
    </div>
  </>;
}
