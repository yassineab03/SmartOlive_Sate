'use client';

import Link from 'next/link';
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import type { Viewer } from '../lib/contracts';
import type { View } from './dashboard';
import { Icon } from './icon';

const labels = { ADMIN: 'Administrateur', AGRONOMIST: 'Agronome', FARMER: 'Exploitant' };
export default function AppShell({ viewer, view, parcelId, onView, onSignOut, signingOut, children }: {
  viewer: Viewer; view: View; parcelId?: string; onView: (view: View) => void;
  onSignOut: () => void; signingOut: boolean; children: ReactNode;
}) {
  const [menu, setMenu] = useState(false);
  const [help, setHelp] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const closeMenu = useCallback(() => { setMenu(false); menuButton.current?.focus(); }, []);
  useEffect(() => {
    if (!menu) return;
    closeButton.current?.focus();
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') closeMenu(); };
    document.addEventListener('keydown', close);
    return () => document.removeEventListener('keydown', close);
  }, [menu, closeMenu]);
  const initials = viewer.identity.displayName.split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase();
  return <div className="app-layout">
    <a href="#main-content" className="skip-link">Aller au contenu</a>
    <aside className={`sidebar${menu ? ' sidebar-open' : ''}`} id="primary-navigation">
      <button ref={closeButton} className="sidebar-close button secondary" aria-label="Fermer la navigation" onClick={closeMenu}>×</button>
      <Link href="/" className="brand"><span className="brand-icon" aria-hidden="true" />OliveSmart</Link>
      <p className="nav-label">ESPACE AGRICOLE</p>
      <nav aria-label="Navigation principale">{([['parcels', 'parcels', 'Mes parcelles'], ['analyses', 'chart', 'Analyses'], ['calendar', 'calendar', 'Calendrier satellite']] as const).map(([key, icon, label]) => parcelId ? <Link key={key} href={`/?view=${key}`} className={key === 'parcels' ? 'nav-item active' : 'nav-item'} onClick={closeMenu}><Icon name={icon} />{label}</Link> : <button key={key} className={`nav-item${view === key ? ' active' : ''}`} aria-current={view === key ? 'page' : undefined} onClick={() => { onView(key); closeMenu(); }}><Icon name={icon} />{label}</button>)}</nav>
      {viewer.identity.roles.includes('ADMIN') && (parcelId
        ? <Link href="/?view=admin" className="nav-item admin-nav" onClick={closeMenu}><Icon name="profile" />Espace administrateur</Link>
        : <button className={`nav-item admin-nav${view === 'admin' ? ' active' : ''}`} aria-current={view === 'admin' ? 'page' : undefined} onClick={() => { onView('admin'); closeMenu(); }}><Icon name="profile" />Espace administrateur</button>)}
      <div className="sidebar-bottom"><div className="satellite-note"><span className="metric-icon"><Icon name="leaf" /></span><div><strong>Au fil des saisons</strong><p>Observations Sentinel-2</p></div></div>
        <button className="nav-item help-button" aria-expanded={help} aria-controls="help-content" onClick={() => setHelp(!help)}><Icon name="help" />Centre d’aide</button>
        {help && <div className="help-content" id="help-content"><p>Ouvrez une parcelle pour consulter son historique, choisir une année et calculer le NDVI du mois suivant.</p><p>Une prévision nécessite six mois consécutifs d’observations valides.</p></div>}
        <div className="sidebar-account"><span className="avatar">{initials}</span><div className="account-copy"><strong>{viewer.identity.displayName}</strong><small>{viewer.identity.roles.map(role => labels[role]).join(' · ')}</small></div></div>
        <button className="text-button logout" onClick={onSignOut} disabled={signingOut}>{signingOut ? 'Déconnexion…' : 'Se déconnecter'}</button>
      </div>
    </aside>
    {menu && <button className="nav-backdrop" aria-label="Fermer le volet de navigation" onClick={closeMenu} />}
    <div className="app-main"><header className="workspace-topbar"><div className="breadcrumb"><button ref={menuButton} className="menu-toggle button secondary" aria-label={menu ? 'Fermer le menu' : 'Ouvrir le menu'} aria-expanded={menu} aria-controls="primary-navigation" onClick={() => setMenu(!menu)}><Icon name="menu" /></button><span>OliveSmart</span><span aria-hidden="true">›</span><strong>{parcelId ? 'Fiche parcelle' : view === 'admin' ? 'Espace administrateur' : view === 'calendar' ? 'Calendrier satellite' : view === 'analyses' ? 'Analyses' : 'Vue d’ensemble'}</strong></div><div className="topbar-right"><span className="connection-label">{viewer.demo ? 'Mode démonstration' : 'Espace connecté'}</span><a className="avatar" href="#main-content" aria-label="Aller au tableau de bord">{initials}</a></div></header>
      <main className="workspace-content" id="main-content" tabIndex={-1}>{children}</main><footer className="workspace-footer"><span>OliveSmart · Suivi des oliveraies</span><span>Observations satellite et prévisions NDVI</span></footer>
    </div>
  </div>;
}
