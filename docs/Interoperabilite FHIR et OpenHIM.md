# Guide Approfondi : Interopérabilité HL7 FHIR R4 & OpenHIM

Ce document explique en profondeur le coeur d'interopérabilité de la plateforme **HMS Clinical Resource Manager** : pourquoi elle est nativement interopérable au sens des standards **HL7 FHIR R4** et **OpenHIE**, comment fonctionnent ses mécanismes internes (OpenHIM, `Subscription` HAPI FHIR, anti-boucle `meta.source`, cloisonnement multi-établissements) et comment raccorder un système hospitalier tiers sans modifier le code de l'application.

---

## 1. En quoi l'architecture est-elle réellement interopérable ?

### API propriétaire classique vs Architecture FHIR-native + OpenHIM

Dans une application web traditionnelle, exposer une API REST revient souvent à imposer aux partenaires un format JSON propriétaire (`/api/v1/beds`, statuts maison, jetons internes). Chaque nouveau logiciel hospitalier (OpenMRS, Bahmni, DHIS2, Odoo, logiciel du SAMU) nécessite alors un développement spécifique.

Notre plateforme repose sur trois piliers qui suppriment ce couplage :

1. **Un modèle de données universel (HL7 FHIR R4)** :
   - Les systèmes externes **n'appellent jamais l'API applicative FastAPI (`/api/v1/*`)**.
   - Ils manipulent directement des ressources normalisées HL7 FHIR R4 :
     - `Organization` : établissement hospitalier.
     - `Location` : service (`physicalType = wa`) ou lit (`physicalType = bd`) avec les codes universels HL7 v2-0116 (`U` Unoccupied, `O` Occupied, `H` Housekeeping, `C` Closed, `K` Isolated/Reserved).
     - `Device` : équipement d'oxygénothérapie (concentrateur, bouteille, respirateur) et niveau en `%` (`Device.property.valueQuantity`).
     - `BiologicallyDerivedProduct` : poche ou lot de sang (`productCategory = fluid`, groupe sanguin, composant, quantité, date d'expiration).
     - `SupplyRequest` / `SupplyDelivery` : réservation temporaire et mouvement de stock.
2. **Une source de vérité clinique unique (HAPI FHIR R4)** :
   - PostgreSQL ne stocke aucune donnée médicale ou logistique (uniquement les comptes, les règles de seuils et le journal d'audit).
   - FastAPI traduit à la volée les ressources FHIR en objets légers pour l'interface React. Toute écriture faite par un système tiers dans HAPI FHIR est immédiatement la vérité pour toute la plateforme.
3. **Une couche de médiation dédiée (OpenHIM, modèle OpenHIE)** :
   - Aucun système externe n'accède directement à HAPI FHIR ni à FastAPI.
   - **OpenHIM** centralise l'authentification des partenaires, le routage, la journalisation complète des échanges et le rejeu en cas de panne.

```mermaid
flowchart LR
    UI["Interface React (:5173)"] <-->|"REST DTO + WebSocket /ws/{org}"| API["Backend FastAPI (:8000)"]
    API <-->|"Lecture / Écriture directe<br/>meta.source = urn:app:clinical-manager"| HAPI["HAPI FHIR R4 (:8080)<br/>Source de vérité clinique"]
    HAPI -->|"Subscriptions entrantes (rest-hook)<br/>X-Webhook-Secret"| API
    HAPI -->|"Subscriptions sortantes (rest-hook)<br/>Basic Auth hapi-subscription"| HIM["OpenHIM Core (:5001 / :8081)<br/>Tour de contrôle OpenHIE"]
    EHR["SIH Tiers : OpenMRS / Simulateur (:8090)"] -->|"PUT / GET /fhir/*<br/>Basic Auth external-ehr<br/>meta.source = urn:client:..."| HIM
    HIM -->|"Channel FHIR-Passthrough"| HAPI
    HIM -->|"Channel FHIR-Outbound-Events"| EHR
```

---

## 2. Vue d'ensemble des briques construites en Phase 4

1. **Pont réseau conteneurs <-> hôte (`docker-compose.yml`)** :
   - En développement local, `hapi-fhir` et `openhim-core` tournent dans Docker tandis que FastAPI (`:8000`) et le simulateur (`:8090`) tournent sur l'hôte Linux.
   - L'entrée `extra_hosts: ["host.docker.internal:host-gateway"]` permet aux conteneurs d'appeler les webhooks hébergés sur l'hôte.
2. **Provisioning automatisé (`backend/app/cli/setup_interop.py`)** :
   - Configure de manière idempotente les **Clients** et **Channels** dans OpenHIM ainsi que les **7 Subscriptions** dans HAPI FHIR R4.
3. **Simulateur de SIH externe (`simulator/`)** :
   - Projet Python autonome (sans aucun import depuis `backend/` ou `frontend/`), jouant le rôle d'un serveur OpenMRS : il lit et modifie des lits via OpenHIM (`:5001`) et écoute les notifications sortantes sur `:8090`.

---

## 3. Zoom 1 : Les `Subscription` HAPI FHIR R4 sous le capot

### Pourquoi des `Subscription` plutôt que du *polling* ?
Interroger HAPI FHIR toutes les quelques secondes gaspille des ressources et introduit de la latence. En FHIR R4, une ressource `Subscription` avec `channel.type = "rest-hook"` demande au moteur JPA de HAPI FHIR d'évaluer chaque écriture (`POST`, `PUT`, `DELETE`) en base et de pousser immédiatement la ressource modifiée en HTTP vers un destinataire.

### Comment HAPI FHIR R4 évalue `Subscription.criteria` ?
HAPI FHIR v8 impose deux règles strictes sur le champ `criteria` :
1. Le critère doit contenir une requête FHIR valide avec au moins un paramètre de recherche (`Type?param=valeur`). Un type nu comme `"Location"` est rejeté.
2. Le paramètre utilisé doit exister dans la spécification **FHIR R4** de cette ressource précise :
   - Sur `Location` : R4 ne possède **pas** le paramètre `physical-type` (introduit seulement en R5). On s'abonne donc à `Location?status=active,suspended,inactive` et notre parseur FastAPI (`app/fhir/webhook_parser.py`) filtre en mémoire les services (`wa`) et les lits (`bd`).
   - Sur `Device` : `Device?status=active,inactive`.
   - Sur `SupplyRequest` : `SupplyRequest?status=active,completed,cancelled`.
   - Sur `BiologicallyDerivedProduct` : en R4, cette ressource ne définit aucun paramètre de recherche métier propre (même pas `status`), uniquement les paramètres communs à toute ressource FHIR. Le critère `BiologicallyDerivedProduct?_lastUpdated=ge2020-01-01` est donc l'astuce conforme R4 qui capture 100 % des créations et mises à jour de poches de sang.

### Comment HAPI livre concrètement le webhook (`PUT` vs `POST`) ?
Selon la spécification officielle FHIR R4 `rest-hook`, lorsque `channel.payload = "application/fhir+json"` est défini sur un `endpoint` comme `http://host.docker.internal:8000/api/v1/webhooks/fhir` :
- Lors d'une création ou modification, HAPI FHIR n'envoie **pas** un `POST` sur l'URL racine : il exécute **`PUT {endpoint}/{ResourceType}/{id}`** (ex. `PUT .../webhooks/fhir/Location/1005`) avec le JSON complet de la ressource dans le corps HTTP, ainsi que les en-têtes déclarés dans `channel.header` (`X-Webhook-Secret: ...`).
- Lors d'une suppression, il exécute **`DELETE {endpoint}/{ResourceType}/{id}`**.
- Notre routeur FastAPI (`app/api/v1/webhooks.py`) et le récepteur du simulateur (`simulator/sim/receiver.py`) supportent à la fois ce `PUT`/`DELETE` natif R4 et le `POST` générique (ressource unitaire ou `Bundle`).

---

## 4. Zoom 2 : Pourquoi OpenHIM est bien plus qu'un simple reverse-proxy

On pourrait se demander : *« Pourquoi ne pas mettre simplement Nginx ou Caddy devant HAPI FHIR ? »*
Un reverse-proxy web classique achemine du trafic HTTP, mais ne comprend pas les enjeux d'intégration hospitalière. **OpenHIM** apporte **5 capacités critiques** :

1. **Authentification et contrôle d'accès par partenaire (`Clients` & `Roles`)** :
   - Chaque hôpital ou logiciel tiers possède son propre `clientID` (mot de passe hashé `sha512(mot_de_passe + sel)` ou certificat TLS mutuel `mTLS`).
   - Un canal (`Channel`) n'autorise que les rôles déclarés dans `allow` (ex. `fhir-external-ehr` sur `FHIR-Passthrough`, `fhir-internal-notifier` sur `FHIR-Outbound-Events`). On peut couper l'accès d'un partenaire en une seconde sans toucher aux autres.
2. **Boîte noire d'audit médical complet (`Transactions`)** :
   - Pour chaque échange, OpenHIM stocke dans MongoDB la requête entrante, les en-têtes, la route empruntée, la réponse de HAPI FHIR, la durée en millisecondes et le statut (`Successful`, `Completed`, `Failed`). En cas de litige (« pourquoi ce lit a-t-il été libéré à 02h14 ? »), la preuve complète est consultable dans OpenHIM Console (`:9000`).
3. **Résilience et Rejeu (`Rerun` manuel ou `Auto-Retry`)** :
   - Si le serveur OpenMRS d'un partenaire est éteint pendant une coupure électrique au moment où un infirmier occupe un lit dans React, la notification sortante échoue sur le Channel `FHIR-Outbound-Events`.
   - OpenHIM place automatiquement la transaction en file d'échec et peut la **rejouer automatiquement** (ou en 1 clic par un administrateur) dès le retour du serveur partenaire. Aucune information clinique n'est perdue.
4. **Diffusion multi-destinataires (*Fan-out* zéro code)** :
   - Un Channel OpenHIM accepte **une route primaire et autant de routes secondaires que souhaité**.
   - Si demain une modification de stock de sang doit prévenir *à la fois* OpenMRS, la banque nationale du sang et un tableau de bord ministériel DHIS2, il suffit d'ajouter 2 routes secondaires dans `FHIR-Outbound-Events`. HAPI FHIR n'envoie toujours qu'un seul message.
5. **Médiateurs de traduction (`Mediators`) pour les systèmes anciens** :
   - Si un vieil automate de laboratoire ou un ERP (ex. Odoo, HL7 v2 ADT) ne parle pas FHIR R4, on intercale un petit microservice *OpenHIM Mediator* sur sa route : il traduit FHIR R4 <-> HL7 v2 ou REST propriétaire, laissant HAPI FHIR et notre application 100 % purs.

---

## 5. Zoom 3 : La machine à états anti-boucle (`meta.source`)

Dans une architecture bidirectionnelle temps réel, tout changement part vers l'intérieur **et** vers l'extérieur. Le champ standard FHIR `Resource.meta.source` (URI identifiant le système auteur de la version courante) sert de coupe-circuit déterministe.

```mermaid
sequenceDiagram
    participant Sim as "SIH Tiers (OpenMRS)"
    participant HIM as "OpenHIM (:5001)"
    participant HAPI as "HAPI FHIR (:8080)"
    participant API as "FastAPI (:8000)"
    participant UI as "React (:5173)"

    Note over Sim,UI: Cas 1 - Modification externe (OpenMRS libère un lit)
    Sim->>HIM: PUT /fhir/Location/1005 (meta.source = urn:client:openmrs-simulator)
    HIM->>HAPI: Route vers HAPI FHIR
    par Notification interne
        HAPI->>API: PUT /webhooks/fhir/Location/1005
        Note right of API: source != urn:app:clinical-manager -> TRAITÉ
        API->>UI: WebSocket BED_UPDATED (source = "external") + Alertes
    and Notification sortante
        HAPI->>HIM: PUT /outbound/fhir/Location/1005
        HIM->>Sim: Route vers récepteur (:8090)
        Note left of Sim: source == urn:client:openmrs-simulator -> IGNORÉ (anti-boucle)
    end

    Note over Sim,UI: Cas 2 - Modification interne (Un soignant occupe un lit dans React)
    UI->>API: PATCH /api/v1/beds/1005/status (OCCUPIED)
    API->>HAPI: PUT /fhir/Location/1005 (meta.source = urn:app:clinical-manager)
    API->>UI: WebSocket BED_UPDATED (source = "internal") + Alertes
    par Notification interne
        HAPI->>API: PUT /webhooks/fhir/Location/1005
        Note right of API: source == urn:app:clinical-manager -> IGNORÉ (anti-boucle)
    and Notification sortante
        HAPI->>HIM: PUT /outbound/fhir/Location/1005
        HIM->>Sim: Route vers récepteur (:8090)
        Note left of Sim: source != urn:client:openmrs-simulator -> REÇU & ENREGISTRÉ
    end
```

### Matrice de décision complète

| Émetteur de l'écriture | Valeur de `meta.source` écrite dans HAPI | Réaction de FastAPI (`/webhooks/fhir`) | Réaction du SIH Tiers (`/outbound/fhir`) |
|---|---|---|---|
| **Notre application** (clic dans React) | `urn:app:clinical-manager` | **Ignore** (`self_origin`, car déjà diffusé en direct par le service FastAPI) | **Traite** la mise à jour provenant de notre application |
| **Simulateur / OpenMRS** (via OpenHIM) | `urn:client:openmrs-simulator` | **Traite** : évalue les `AlertRule` et diffuse en WebSocket (`source: "external"`) | **Ignore** son propre écho (`self_origin`) |
| **Autre partenaire B** (ex. SAMU) | `urn:client:samu-national` | **Traite** et diffuse en WebSocket (`source: "external"`) | **Traite** aussi (OpenMRS apprend ce que le SAMU a modifié !) |

Remarque la troisième ligne : si deux partenaires externes différents (`openmrs` et `samu`) sont connectés à OpenHIM avec chacun leur propre `meta.source`, une mise à jour envoyée par le SAMU sera automatiquement répercutée à la fois sur **notre écran React** et sur **OpenMRS**, sans qu'aucun des trois ne boucle !

---

## 6. Zoom 4 : Isolation multi-établissements vis-à-vis des partenaires externes

### Comment chaque ressource FHIR est rattachée à son hôpital (Tenant) ?
Dans HAPI FHIR R4, chaque ressource porte explicitement son établissement propriétaire :

| Ressource FHIR R4 | Champ de rattachement à l'hôpital | Paramètre de recherche FHIR R4 |
|---|---|---|
| `Organization` | `id` (ex. `1001` pour CHU Fann, `1002` pour Hôpital Thiès) | `_id=1001` |
| `Location` *(Service & Lit)* | `managingOrganization.reference = "Organization/1001"` | `?organization=Organization/1001` |
| `Device` *(Oxygène)* | `owner.reference = "Organization/1001"` | `?organization=Organization/1001` |
| `BiologicallyDerivedProduct` *(Sang)* | `meta.tag` (`system: "urn:hms:tenant"`, `code: "Organization/1001"`) | `?_tag=urn:hms:tenant\|Organization/1001` |
| `SupplyRequest` *(Réservation)* | `meta.tag` (`system: "urn:hms:tenant"`, `code: "Organization/1001"`) | `?_tag=urn:hms:tenant\|Organization/1001` |

Lorsqu'un événement externe arrive sur FastAPI via webhook, `webhook_parser.py` extrait cet identifiant d'hôpital et ne diffuse la mise à jour **que** sur le canal WebSocket `/ws/{organization_id}` de cet établissement (et n'évalue que les règles d'alerte de cet établissement).

### Comment empêcher en production l'OpenMRS de l'Hôpital A de modifier l'Hôpital B ?
- **Niveau 1 (MVP actuel, `FHIR-Passthrough`)** : adapté à un réseau de confiance (ex. bus national ou démonstration) où le partenaire authentifié respecte son périmètre `Organization/{id}`.
- **Niveau 2 (Verrouillage strict par hôpital en production avec OpenHIM)** :
  1. On crée un `Client` OpenHIM distinct par hôpital : `openmrs-fann` (rôle `tenant-1001`) et `openmrs-thies` (rôle `tenant-1002`).
  2. Pour le **flux entrant** : on expose un Channel par établissement (ex. `^/tenant/1001/fhir/.*$` autorisé uniquement au rôle `tenant-1001`) associé à un petit médiateur de garde qui vérifie (ou injecte de force) `Organization/1001` avant d'écrire dans HAPI FHIR, rejetant en `403` toute référence à `Organization/1002`.
  3. Pour le **flux sortant** : on restreint le critère de la `Subscription` HAPI destinée à cet hôpital (ex. `Location?organization=Organization/1001` et `Device?organization=Organization/1001`) afin que l'OpenMRS de Fann ne reçoive physiquement jamais les notifications de Thiès.

---

## 7. Guide pratique : Connecter un nouveau système tiers en 3 étapes

Aucun redéploiement du backend ni du frontend n'est nécessaire.

### Étape 1 : Créer le compte partenaire dans OpenHIM
- Ouvrir OpenHIM Console (`http://localhost:9000` en local) -> menu **Clients** -> **+ Client**.
- Définir un `Client ID` (ex. `bahmni-fann`), attribuer le rôle `fhir-external-ehr` et configurer son authentification (Basic Auth ou certificat client TLS).

### Étape 2 : Lire et écrire en FHIR R4 via le routeur OpenHIM (`:5001` / `:5000`)

1. **Lister les lits d'un établissement** :
```bash
curl -u "external-ehr:<mot-de-passe>" \
  -H "Accept: application/fhir+json" \
  "http://localhost:5001/fhir/Location?organization=Organization/1001"
```

2. **Mettre à jour le statut d'un lit (`PUT /fhir/Location/{id}`)** :
Envoyer la ressource `Location` complète avec :
- `meta.source` identifiant le système tiers (ex. `"urn:client:bahmni-fann"`),
- `operationalStatus.code` positionné sur `"U"` (Libre), `"O"` (Occupé), `"H"` (Nettoyage) ou `"C"` (Fermé).

```json
{
  "resourceType": "Location",
  "id": "1005",
  "meta": {
    "source": "urn:client:bahmni-fann"
  },
  "status": "active",
  "mode": "instance",
  "name": "Lit Réa-01",
  "operationalStatus": {
    "system": "http://terminology.hl7.org/CodeSystem/v2-0116",
    "code": "U",
    "display": "Unoccupied"
  },
  "physicalType": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/location-physical-type",
        "code": "bd",
        "display": "Bed"
      }
    ]
  },
  "managingOrganization": {
    "reference": "Organization/1001"
  },
  "partOf": {
    "reference": "Location/1003",
    "display": "Réanimation Polyvalente"
  }
}
```

### Étape 3 : Recevoir les événements sortants en temps réel
- Le partenaire expose un endpoint HTTP acceptant `PUT /{chemin}/{ResourceType}/{id}` avec un corps `application/fhir+json` (et ignore les messages portant son propre `meta.source`).
- Dans OpenHIM Console -> **Channels** -> **`FHIR-Outbound-Events`** -> onglet **Routes** : ajouter l'adresse du serveur partenaire comme nouvelle route. Dès la sauvegarde, chaque clic effectué dans l'interface React lui est transmis et tracé dans OpenHIM.
