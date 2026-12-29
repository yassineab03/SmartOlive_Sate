// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom/vitest';
import type { AdminUser, ParcelSummary, Viewer } from '../../lib/contracts';

const mocks=vi.hoisted(()=>({request:vi.fn(),post:vi.fn()}));
vi.mock('../../lib/client',async importOriginal=>({...await importOriginal<typeof import('../../lib/client')>(),...mocks}));
vi.mock('../../components/admin-account',()=>({default:()=> <p>Formulaires de mon compte</p>}));
import { RequestError } from '../../lib/client';
import AdminManagement from '../../components/admin-management';

const viewer:Viewer={demo:false,identity:{id:'admin',email:'admin@example.test',displayName:'Admin',roles:['ADMIN']}};
let users:AdminUser[],parcels:ParcelSummary[],grants:Map<string,Set<string>>;
let listFailure:unknown,createFailure:unknown,mutationFailure:unknown;
const callbacks={onUpdate:vi.fn(),onExpire:vi.fn(),onPasswordChanged:vi.fn()};
function page<T>(items:T[],query:URLSearchParams){
  const index=Number(query.get('page')??0),size=Number(query.get('size')??10);
  return {items:items.slice(index*size,(index+1)*size),page:index,size,totalElements:items.length,totalPages:Math.ceil(items.length/size)};
}
beforeEach(()=>{
  vi.clearAllMocks();listFailure=createFailure=mutationFailure=undefined;
  users=[{id:'admin',email:'admin@example.test',displayName:'Admin',role:'ADMIN',enabled:true},
    {id:'farmer',email:'farmer@example.test',displayName:'Exploitant initial',role:'FARMER',enabled:true},
    {id:'agro',email:'agro@example.test',displayName:'Agronome initial',role:'AGRONOMIST',enabled:true},
    {id:'inactive',email:'inactive@example.test',displayName:'Compte inactif',role:'FARMER',enabled:false},
    ...Array.from({length:8},(_,n)=>({id:'extra'+n,email:`extra${n}@example.test`,displayName:`Autre compte ${n}`,role:'FARMER' as const,enabled:true}))];
  parcels=Array.from({length:12},(_,n)=>({id:`parcel${n+1}`,name:`Parcelle ${n+1}`,sourceId:`SOURCE_${n+1}`,region:'Doukkala'}));
  grants=new Map([['farmer',new Set(['parcel1'])],['inactive',new Set(['parcel2'])]]);
  mocks.request.mockImplementation(async(path:string,options?:RequestInit)=>{
    const url=new URL(path,'http://test/'),query=url.searchParams;
    const pathname=url.pathname.slice(1);
    if(pathname==='admin/users'){
      if(listFailure)throw listFailure;
      const q=(query.get('q')||'').toLowerCase(),role=query.get('role');
      return page(users.filter(u=>(!role||u.role===role)&&`${u.email} ${u.displayName}`.toLowerCase().includes(q)),query);
    }
    if(pathname==='admin/parcels'){
      const selected=query.get('assignedTo'),q=(query.get('q')||'').toLowerCase();
      return page(parcels.filter(p=>(!selected||grants.get(selected)?.has(p.id))&&`${p.name} ${p.region} ${p.sourceId}`.toLowerCase().includes(q)),query);
    }
    const target=/^admin\/parcels\/([^/]+)\/access\/([^/]+)$/.exec(pathname);
    if(target){
      if(mutationFailure)throw mutationFailure;
      const set=grants.get(target[2])||new Set<string>();
      if(options?.method==='PUT')set.add(target[1]);else set.delete(target[1]);grants.set(target[2],set);return;
    }
    throw new Error('Unexpected test route');
  });
  mocks.post.mockImplementation(async(_path:string,body:{displayName:string;email:string;password:string;role:AdminUser['role']})=>{
    if(createFailure)throw createFailure;
    const user:AdminUser={id:'created',email:body.email,displayName:body.displayName,role:body.role,enabled:true};users.push(user);
    return {id:user.id,email:user.email,displayName:user.displayName,roles:[user.role]};
  });
});
afterEach(cleanup);
function setup(demo=false){render(<AdminManagement viewer={{...viewer,demo}} {...callbacks}/>);return userEvent.setup();}
async function createUser(ui:ReturnType<typeof userEvent.setup>,role='FARMER'){
  await ui.type(screen.getByLabelText('Nom du nouvel utilisateur'),' Nouveau compte ');
  await ui.type(screen.getByLabelText('Email du nouvel utilisateur'),'new@example.test');
  await ui.type(screen.getByLabelText('Mot de passe initial'),'NewUserPassword2026!');
  await ui.selectOptions(screen.getByLabelText('Rôle du nouvel utilisateur'),role);
  await ui.click(screen.getByRole('button',{name:'Créer le compte'}));
}
async function manage(ui:ReturnType<typeof userEvent.setup>,name='Exploitant initial'){
  await ui.click(await screen.findByRole('button',{name:`Gérer les parcelles de ${name}`}));
  await screen.findByRole('heading',{name:'Parcelles affectées'});
}
it('searches and paginates users, filters roles and distinguishes global administrators',async()=>{
  const ui=setup();await screen.findByText('Exploitant initial');expect(screen.getByText('Accès global')).toBeVisible();
  const pagination=screen.getByRole('navigation',{name:'Pagination des utilisateurs'});
  await ui.click(within(pagination).getByRole('button',{name:'Suivant'}));await screen.findByText('Autre compte 7');
  await ui.click(within(screen.getByRole('navigation',{name:'Pagination des utilisateurs'})).getByRole('button',{name:'Précédent'}));await screen.findByText('Exploitant initial');
  await ui.selectOptions(screen.getByLabelText('Filtrer par rôle'),'AGRONOMIST');await screen.findByText('Agronome initial');
  await waitFor(()=>expect(screen.queryByText('Exploitant initial')).not.toBeInTheDocument());
  await ui.type(screen.getByLabelText('Nom ou email'),'introuvable');await ui.click(screen.getByRole('button',{name:'Rechercher un compte'}));
  await screen.findByText('Aucun compte ne correspond à votre recherche.');
});
it('creates a farmer and manages real state transitions for grant, cancellation and revoke',async()=>{
  const ui=setup();await createUser(ui);await screen.findByText('Le compte new@example.test a été créé.');
  await screen.findByText('Aucune parcelle affectée à ce compte.');
  await ui.click(await screen.findByRole('button',{name:'Affecter Parcelle 1'}));
  await screen.findByText('Accès accordé à Parcelle 1.');
  await ui.click(await screen.findByRole('button',{name:'Retirer l’accès à Parcelle 1'}));
  await ui.click(screen.getByRole('button',{name:'Annuler'}));expect(screen.queryByText('Retirer l’accès à cette parcelle ?')).not.toBeInTheDocument();
  await ui.click(screen.getByRole('button',{name:'Retirer l’accès à Parcelle 1'}));
  await ui.click(screen.getByRole('button',{name:'Confirmer le retrait'}));await screen.findByText('Accès retiré pour Parcelle 1.');
  await screen.findByText('Aucune parcelle affectée à ce compte.');expect(grants.get('created')?.size).toBe(0);
  await ui.click(screen.getByRole('button',{name:'Changer d’utilisateur'}));await screen.findByRole('heading',{name:'Comptes utilisateurs'});
});
it('searches all available parcels and supports parcel pagination',async()=>{
  const ui=setup();await manage(ui);
  const pagination=screen.getByRole('navigation',{name:'Pagination des parcelles disponibles'});
  await ui.click(within(pagination).getByRole('button',{name:'Suivant'}));await screen.findByRole('button',{name:'Affecter Parcelle 12'});
  await ui.click(within(screen.getByRole('navigation',{name:'Pagination des parcelles disponibles'})).getByRole('button',{name:'Précédent'}));await screen.findByRole('button',{name:'Affecter Parcelle 2'});
  await ui.type(screen.getByLabelText('Nom, identifiant ou région'),'inconnue');await ui.click(screen.getByRole('button',{name:'Rechercher une parcelle'}));
  expect(await screen.findByText('Aucune parcelle ne correspond à votre recherche.')).toBeVisible();
});
it('inactive accounts permit revocation while grant buttons remain disabled',async()=>{
  const ui=setup();await manage(ui,'Compte inactif');
  expect(await screen.findByRole('button',{name:'Affecter Parcelle 1'})).toBeDisabled();
  await ui.click(await screen.findByRole('button',{name:'Retirer l’accès à Parcelle 2'}));
  await ui.click(screen.getByRole('button',{name:'Confirmer le retrait'}));await screen.findByText('Aucune parcelle affectée à ce compte.');
});
it('administrators get global access and are not routed to individual assignments after creation',async()=>{
  const ui=setup();await createUser(ui,'ADMIN');await screen.findByText('Le compte new@example.test a été créé.');
  await ui.click(screen.getByRole('button',{name:'Accès aux parcelles'}));await screen.findByRole('button',{name:'Choisir un utilisateur'});
  await ui.click(screen.getByRole('button',{name:'Choisir un utilisateur'}));expect(await screen.findByRole('heading',{name:'Comptes utilisateurs'})).toBeVisible();
  expect(screen.queryByRole('heading',{name:'Parcelles affectées'})).not.toBeInTheDocument();
});
it('list failures are visible and retry reloads the actual list',async()=>{
  listFailure=new RequestError(503,'Liste indisponible');const ui=setup();await screen.findByText('Liste indisponible');
  listFailure=undefined;await ui.click(screen.getByRole('button',{name:'Réessayer'}));expect(await screen.findByText('Exploitant initial')).toBeVisible();
  expect(screen.queryByText('Liste indisponible')).not.toBeInTheDocument();
});
it('expired list sessions notify the parent',async()=>{
  listFailure=new RequestError(401,'Session expirée');setup();await waitFor(()=>expect(callbacks.onExpire).toHaveBeenCalled());
});
it('creation errors preserve the form and expired sessions notify the parent',async()=>{
  createFailure='offline';const ui=setup();await createUser(ui);await screen.findByText('La demande n’a pas pu être enregistrée.');
  createFailure=new RequestError(401,'Session expirée');await ui.click(screen.getByRole('button',{name:'Créer le compte'}));await waitFor(()=>expect(callbacks.onExpire).toHaveBeenCalled());
});
it('failed grants can be retried and revoked sessions are reported',async()=>{
  const ui=setup();await manage(ui);mutationFailure=new RequestError(503,'Échec affectation');
  await ui.click(await screen.findByRole('button',{name:'Affecter Parcelle 2'}));await screen.findByText('Échec affectation');
  mutationFailure=undefined;await ui.click(screen.getByRole('button',{name:'Affecter Parcelle 2'}));await screen.findByText('Accès accordé à Parcelle 2.');
  mutationFailure=new RequestError(401,'Session expirée');await ui.click(await screen.findByRole('button',{name:'Retirer l’accès à Parcelle 2'}));
  await ui.click(screen.getByRole('button',{name:'Confirmer le retrait'}));await waitFor(()=>expect(callbacks.onExpire).toHaveBeenCalled());
});
it('profile navigation and demo restrictions do not expose real administration',async()=>{
  const ui=setup(true);await screen.findByText('La gestion des utilisateurs nécessite une connexion aux services réels.');expect(mocks.request).not.toHaveBeenCalled();
  await ui.click(screen.getByRole('button',{name:'Mon compte'}));expect(screen.getByText('Formulaires de mon compte')).toBeVisible();
});
