# Contrat Temps Réel WebSocket (`/ws/{organization_id}`)

Ce document complète `docs/openapi.json` pour la Phase 3 (Frontend React `useResourceWebSocket`) et la Phase 4 (interopérabilité OpenHIM / HAPI FHIR).

## 1. Connexion & Authentification

- **URL** : `ws://<host>:8000/ws/{organization_id}?token=<access_jwt>`
  - Alternative pour clients non-navigateur : header `Authorization: Bearer <access_jwt>`.
- **Isolation multi-tenant** :
  - `PLATFORM_ADMIN` peut s'abonner à n'importe quel `{organization_id}`.
  - `HOSPITAL_ADMIN`, `STAFF_MANAGER` et `EXTERNAL_READER` ne peuvent s'abonner qu'à leur propre `organization_fhir_id`.
  - Toute tentative sans jeton valide, avec utilisateur inactif ou sur un autre établissement est fermée immédiatement avec le code WebSocket **`1008`** (`Policy Violation`).
- **Keepalive** : envoyer la chaîne brute `"ping"` retourne `{"type": "PONG"}`.

## 2. Enveloppe JSON des événements

Tous les messages poussés par le serveur suivent le format `WsEvent` :

```json
{
  "type": "BED_UPDATED",
  "organization_id": "org-1",
  "timestamp": "2026-12-20T16:30:00Z",
  "source": "internal",
  "payload": {
    "id": "bed-1",
    "organization_fhir_id": "org-1",
    "name": "Lit R-01",
    "ward_id": "ward-1",
    "ward_name": "Réanimation",
    "room_number": "101",
    "status": "OCCUPIED"
  }
}
```

- `source` vaut `"internal"` pour une action déclenchée via l'API REST FastAPI, ou `"external"` pour une modification provenant d'un SIH tiers (OpenMRS / simulateur via OpenHIM → HAPI FHIR → webhook `/api/v1/webhooks/fhir`).

## 3. Catalogue des événements (`type`)

| `type` | Déclencheur | Schéma de `payload` (voir `docs/openapi.json`) |
|---|---|---|
| `CONNECTED` | Connexion établie | `{"status": "connected"}` |
| `WARD_CREATED` / `WARD_UPDATED` | Création ou édition d'un service | `WardOut` |
| `WARD_DELETED` | Suppression d'un service | `{"id": "<ward_id>"}` |
| `BED_CREATED` / `BED_UPDATED` | Création, édition ou statut d'un lit | `BedOut` |
| `BED_DELETED` | Suppression d'un lit | `{"id": "<bed_id>"}` |
| `OXYGEN_CREATED` / `OXYGEN_UPDATED` | Création, édition ou statut d'un équipement | `OxygenDeviceOut` |
| `OXYGEN_DELETED` | Suppression d'un équipement | `{"id": "<device_id>"}` |
| `BLOOD_CREATED` / `BLOOD_UPDATED` | Création, édition ou statut d'un lot/poche | `BloodProductOut` |
| `BLOOD_DELETED` | Suppression d'un produit sanguin | `{"id": "<product_id>"}` |
| `RESERVATION_CREATED` / `RESERVATION_UPDATED` | Création, confirmation ou annulation | `ReservationOut` |
| `NOTIFICATION_CREATED` / `NOTIFICATION_UPDATED` | Alerte de seuil déclenchée ou acquittée | `NotificationOut` |
| `RESOURCE_DELETED` | Suppression externe via webhook HAPI `DELETE` | `{"id": "<fhir_id>", "resource_type": "<FhirType>"}` |
