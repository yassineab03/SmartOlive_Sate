# Auth service

Service à implémenter avec Java 21, Spring Boot, Spring Security et PostgreSQL.
Possède les comptes, les mots de passe hachés, les rôles et les sessions de
renouvellement. Émet des JWT d'accès signés et gère la connexion, le renouvellement
et la déconnexion.

Rôles métier : administrateur, agronome et exploitant. Les droits sur une parcelle
sont contrôlés par les services métier à partir de l'identifiant utilisateur.
L'inscription ne doit pas permettre de s'attribuer un rôle privilégié.

La gateway et les services métier vérifieront les JWT avec Spring Security ;
ils ne consulteront pas directement les tables de comptes. Le contrat reste
à implémenter : voir `docs/AUTHENTIFICATION.md` à la racine du dépôt.
