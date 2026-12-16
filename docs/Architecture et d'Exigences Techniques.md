# **Fiche d'Architecture et d'Exigences Techniques**

**Projet :** Plateforme Interopérable de Gestion des Ressources Cliniques (Lits, Oxygène, Sang)

**Standard :** HL7 FHIR R4 / Architecture inspirée OpenHIE

**Version :** 1.0 (MVP)

## **1\. Vision et Périmètre Fonctionnel (MVP)**

L'objectif est de concevoir une application web légère, **FHIR-native** et **multi-établissements**, permettant de suivre en temps réel la disponibilité des ressources critiques d'un hôpital, tout en restant nativement interopérable avec tout SIH tiers (OpenMRS, Bahmni, Odoo, etc.) sans couplage direct.

### **Ressources gérées (v1)**

* **Lits** : Disponibilité par service/chambre (Occupé, Libre, En nettoyage, Fermé).  
* **Oxygène** : Équipements (concentrateurs, bouteilles, respirateurs) et niveaux de stock.  
* **Sang** : Produits sanguins par groupe/type et état de disponibilité.

### **Actions métier prioritaires**

* Changement de statut en un clic (libération, occupation, mise en maintenance/nettoyage).  
* Réservation temporaire d'une ressource (ex. réserver un lit ou une poche de sang pour un transfert entrant).  
* Alertes de seuil critique **in-app** (ex. stock d'oxygène ou de sang O- inférieur au seuil défini par l'hôpital).  
* Historique complet des mouvements et modifications (traçabilité).

## **2\. Architecture Globale et Flux de Données**

L'architecture repose sur un **découplage strict** :

* **Réseau interne privé (Option 1\)** : Le backend FastAPI communique directement avec HAPI FHIR (latence minimale pour l'interface utilisateur).  
* **Façade d'interopérabilité** : **OpenHIM** est l'unique point d'entrée et de sortie pour tous les systèmes tiers.

### **Flux bidirectionnels temps réel**

1. **Interne → Externe (Action sur ton App)** :  
   React → FastAPI → HAPI FHIR (écriture directe) → FHIR Subscription déclenchée → OpenHIM (journalisation, routage, rejeu si échec) → Système Tiers (ex. OpenMRS ou simulateur).  
2. **Externe → Interne (Action sur un SIH Tiers)** :  
   Système Tiers → OpenHIM (authentification Client \+ Channel) → HAPI FHIR → FHIR Subscription → Webhook FastAPI → Diffusion **WebSocket** → Mise à jour instantanée de l'interface React.

*Prévention des boucles infinies :* Chaque écriture inclut un tag meta.source identifiant l'émetteur (ex. urn:app:clinical-manager vs urn:client:openmrs) afin que les webhooks ignorent leurs propres événements.

## **3\. Modélisation des Données (Séparation stricte)**

### **A. HAPI FHIR R4 (Source de vérité clinique)**

Aucune donnée clinique n'est dupliquée dans PostgreSQL.

| Entité métier | Ressource FHIR R4 | Champs clés et Cloisonnement |
| :---- | :---- | :---- |
| **Établissement (Tenant)** | Organization | Identifiant racine du multi-tenant (Organization/{id}). |
| **Lits & Services** | Location | physicalType (bd pour lit, wa pour service), operationalStatus (O, U, H, C), partOf, managingOrganization. |
| **Oxygène (Équipements)** | Device | type, status (active, inactive), location, owner (Organization/{id}). |
| **Sang (Poches)** | BiologicallyDerivedProduct | productCategory (fluid), productCode (groupe sanguin), status (available, unavailable), quantity. |
| **Mouvements & Réservations** | SupplyDelivery / SupplyRequest | Trace les transferts, réservations et sorties de stock. |

*Recherche des lits :* en R4, `Location` ne possède **pas** de paramètre de recherche `physical-type` (introduit en R5). Pour isoler les lits (`physicalType = bd`), soit on filtre côté backend après une recherche par `organization`, soit on déclare un `SearchParameter` personnalisé dans HAPI. Une Subscription `Location?physical-type=bd` est **rejetée** par HAPI R4.

### **B. PostgreSQL Applicatif (Données non-cliniques uniquement)**

Géré via SQLAlchemy 2.0 et Alembic :

* users : Comptes, mots de passe hashés (argon2), rôle, organization\_fhir\_id (lien vers le tenant).  
* alert\_rules : Seuils critiques configurés par établissement et type de ressource.  
* in\_app\_notifications : Historique des alertes lues/non lues affichées dans l'interface.  
* audit\_logs : Journal applicatif des actions utilisateurs.

## **4\. Stack Technique et Choix d'Implémentation**

### **Backend (Python)**

* **Framework** : **FastAPI** (asynchrone, documentation OpenAPI native, support WebSockets intégré).  
* **Langage** : **Python 3.13** (version fixée via `uv`).  
* **Gestionnaire de paquets** : **uv** (résolution rapide, pyproject.toml \+ uv.lock).  
* **Base de données & ORM** : **PostgreSQL** \+ **SQLAlchemy 2.0** (async via psycopg 3) \+ **Alembic** pour les migrations.  
* **Client FHIR** : `httpx` (async) pour le transport + **`fhir.resources`** (sous-paquet **`R4B`**, Pydantic v2) pour construire et valider les ressources.  
  * *Pourquoi R4B :* depuis la v7, l'import par défaut de `fhir.resources` est **R5** (ex. `Location.physicalType` y est renommé `form`) et aucun sous-paquet R4 (4.0.1) n'existe plus. R4B (4.3.0) est structurellement compatible avec nos ressources. La v6.x (R4 pur) est exclue car elle dépend de Pydantic v1.  
  * *Confinement :* les modèles `fhir.resources` restent **dans la couche `fhir_client` / mappers**. L'API REST expose des **DTO métier** (ex. `BedOut {id, ward, status}`) ; le frontend ne dépend pas de FHIR.  
  * *Limite :* validation structurelle uniquement ; HAPI reste l'autorité (terminologies, profils).  
* **Authentification & RBAC** : **JWT interne** (Access Token court \+ Refresh Token) géré par FastAPI. Ce choix évite la lourdeur RAM d'un serveur Keycloak sur un VPS unique.  
  * *Rôles :* PLATFORM\_ADMIN, HOSPITAL\_ADMIN, STAFF\_MANAGER, EXTERNAL\_READER.  
  * *Isolation multi-tenant :* Un middleware FastAPI injecte systématiquement le filtre organization\_fhir\_id de l'utilisateur dans toutes les requêtes vers HAPI FHIR.

### **Frontend (Web)**

* **Framework** : **React** (avec **Vite** et **TypeScript**).  
* **Styling & UI** : **Tailwind CSS** (interface légère, responsive pour postes fixes et tablettes en salle).  
* **Temps réel** : Client **WebSocket** natif (ou hook dédié avec reconnexion automatique) connecté à FastAPI par canal de tenant (/ws/{organization\_id}).

### **Interopérabilité (Scénario v1 léger)**

* **OpenHIM Core \+ Console** (+ MongoDB) configuré avec un *Channel* FHIR (/fhir/\*).  
  * *Ports locaux :* API OpenHIM **8081** (HTTPS auto-signé ; 8080 étant pris par HAPI), Console **9000**, Router **5000** (HTTPS) / **5001** (HTTP).  
* **Simulateur Tiers léger** : Un script Python indépendant (ou petit conteneur Docker) qui simule un SIH externe (ex. OpenMRS) en envoyant des PUT /fhir/Location/{id} via OpenHIM et en exposant un endpoint pour recevoir les notifications sortantes.

## **5\. Versions de référence (validées en Phase 1)**

| Composant | Version |
| :---- | :---- |
| PostgreSQL | `postgres:16-alpine` |
| HAPI FHIR | `hapiproject/hapi:v8.12.0-2` (R4, rest-hook activé) |
| MongoDB | `mongo:4.4` |
| OpenHIM Core / Console | `jembi/openhim-core:v8.5.1` / `jembi/openhim-console:v1.18.2` |
| Python | 3.13 (via `uv`) |
| fhir.resources | 8.x, sous-paquet `R4B` |
