"""Exceptions typées de la couche FHIR traduites en réponses HTTP par FastAPI."""


class FhirError(Exception):
    """Erreur de base lors de la communication avec HAPI FHIR."""


class FhirNotFoundError(FhirError):
    """Ressource introuvable ou inaccessible pour le tenant courant."""


class FhirValidationError(FhirError):
    """Requête ou payload rejeté par le serveur FHIR ou les règles métier."""


class FhirConflictError(FhirError):
    """Conflit d'état métier ou de version sur une ressource FHIR."""


class FhirUpstreamError(FhirError):
    """Erreur réseau ou erreur interne (5xx) du serveur HAPI FHIR."""
