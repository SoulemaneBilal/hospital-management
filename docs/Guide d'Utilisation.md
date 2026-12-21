# Guide d'Utilisation & de Présentation HMS Clinical Resource Manager

*Une plateforme claire et instantanée pour savoir, à chaque seconde, quels lits, quels équipements d'oxygène et quelles poches de sang sont disponibles dans un hôpital ou dans tout un réseau d'hôpitaux.*

---

## 1. Pourquoi cette solution ?

Dans un hôpital, **chaque minute compte**. Lorsqu'une ambulance arrive avec un patient en détresse respiratoire ou qu'une urgence chirurgicale nécessite du sang compatible, les équipes soignantes perdent encore trop souvent un temps précieux à passer des appels téléphoniques d'un service à l'autre ou à consulter des cahiers papier déjà dépassés.

**HMS Clinical Resource Manager** répond à ce besoin concret en réunissant sur un seul écran accessible aussi bien sur l'ordinateur du poste infirmier que sur une tablette en salle la disponibilité **en direct** des trois ressources les plus critiques d'un hôpital :

- **Les lits** par service et par chambre (*Libre*, *Occupé*, *Nettoyage*, *Réservé*, *Fermé*).
- **L'oxygène** (*Ventilateurs*, *Concentrateurs* et *Bouteilles O₂*, avec leur niveau restant).
- **La banque de sang** par groupe sanguin (`O-`, `O+`, `A-`, `A+`, `B-`, `B+`, `AB-`, `AB+`) et par type de produit, avec suivi des dates de péremption.

Dès qu'un soignant met à jour une information en un clic, **tous les autres écrans de l'établissement se mettent à jour automatiquement**, sans avoir besoin de recharger la page.

---

## 2. À qui s'adresse l'application ?

Chaque personne accède exactement aux informations et aux actions qui correspondent à son métier :

| Profil | Ce qu'il peut faire au quotidien |
|---|---|
| **Personnel soignant** *(infirmiers, cadres de santé, sages-femmes)* | Mettre à jour l'état d'un lit ou d'un appareil d'oxygène en un clic, enregistrer ou ajuster les poches de sang, réserver une ressource pour un patient en route, prendre en compte les alertes. |
| **Direction de l'hôpital** *(Admin Établissement)* | Tout ce que fait le personnel soignant, plus : organiser les services, ajouter ou retirer des lits et appareils, fixer les seuils d'alerte de sécurité, gérer les comptes de son personnel et consulter l'historique des actions. |
| **Régulation & secours externes** *(SAMU, ambulances, partenaires)* | Consulter en direct les disponibilités de l'hôpital en **lecture seule** (aucun risque de modification involontaire). |
| **Supervision régionale ou nationale** *(Admin Plateforme)* | Suivre plusieurs hôpitaux à la fois grâce au sélecteur d'établissement en haut de l'écran et en ajouter de nouveaux, tout en garantissant que chaque hôpital ne voit que ses propres données. |

---

## 3. Découvrir l'application pas à pas

### Se connecter & adapter l'écran au terrain

- **Connexion simple** : chaque membre du personnel se connecte avec son adresse professionnelle et son mot de passe. Lors d'une démonstration, des **cartes d'accès rapide en un clic** permettent d'essayer immédiatement chaque profil métier (par exemple la directrice du *CHU National de Fann*, le cadre infirmier de *Réanimation*, la régulation *SAMU* ou le directeur de l'*Hôpital Régional de Thiès*).
- **Mode « Garde de nuit »** : le bouton en haut à droite permet de basculer entre le **Mode jour** (fond clair, très lisible) et la **Garde de nuit** (affichage sombre doux qui n'éblouit pas les soignants ni les patients dans les services la nuit).

---

### Tableau de bord La météo de l'hôpital en un coup d'œil

C'est l'écran d'accueil. En haut à droite, le voyant vert **« En direct »** confirme que les chiffres affichés reflètent la situation réelle à l'instant présent.

- Le sélecteur **Périmètre** permet de regarder **Tout l'établissement** ou de zoomer sur un seul service (par exemple *Réanimation Polyvalente*, *Urgences Adultes* ou *Maternité & Néonatologie*).
- **4 cartes principales** résument instantanément l'essentiel :
  1. **Lits libres** et taux d'occupation.
  2. **Oxygène disponible**, appareils en cours d'utilisation et appareils en maintenance.
  3. **Banque de sang disponible** (nombre total d'unités prêtes à l'emploi et signalement des poches proches de la date limite).
  4. **Réservations actives & alertes non lues**.

---

### Lits & Services Mettre à jour un lit en un seul clic

Cet écran affiche tous les lits regroupés ou filtrables par service et par état. Chaque lit porte un statut clair, toujours accompagné de son libellé :

- **Libre** : prêt à accueillir un patient.
- **Occupé** : un patient est actuellement installé.
- **Nettoyage** : le patient vient de sortir, la chambre est en cours de préparation.
- **Réservé** : mis de côté temporairement pour un patient qui arrive.
- **Fermé** : indisponible temporairement (travaux, isolement, matériel manquant).

**En pratique :** un seul clic sur le bouton du nouveau statut suffit pour prévenir instantanément les admissions, les urgences et l'équipe de nettoyage. Le bouton **Réserver** permet aussi de bloquer un lit libre pour une urgence entrante.

La direction de l'hôpital peut également créer ou modifier des services et des lits ; par sécurité, l'application empêche de supprimer un service tant que des lits y sont encore rattachés.

---

### Oxygène Localiser le bon appareil et vérifier son niveau

L'écran **Oxygène** recense tous les équipements d'oxygénothérapie de l'hôpital par catégorie :

- **Ventilateur** (respirateur)
- **Concentrateur**
- **Bouteille O₂**

Pour chaque appareil, les équipes voient immédiatement dans quel service il se trouve, son état (**Disponible**, **Utilisé**, **Réservé**, **Maintenance**, **Hors service**) et sa **jauge de niveau de 0 à 100 %**. En un geste, un soignant peut ajuster le niveau restant ou signaler qu'un appareil part en maintenance.

---

### Banque de Sang Sécuriser les réserves et éviter le gaspillage

L'écran **Banque de Sang** organise les stocks par **groupe sanguin** (`O-`, `O+`, `A-`, `A+`, `B-`, `B+`, `AB-`, `AB+`) et par **type de produit** :

- **CGR** *(Concentré érythrocytaire)*
- **Sang total**
- **Plasma**
- **Plaquettes**

**Protection contre les pertes :** toute poche ou tout lot dont la date de péremption arrive dans **7 jours ou moins** est automatiquement mis en évidence par un repère visuel ambre (et en rouge si la date est dépassée). Les équipes peuvent ainsi prioriser ces poches à temps et renouveler le stock avant toute rupture.

---

### Réservations Préparer l'arrivée d'une urgence

Lorsqu'une ambulance ou un autre service annonce l'arrivée imminente d'un patient, le personnel soignant peut **réserver temporairement** un lit libre, un appareil d'oxygène disponible ou un nombre précis de poches de sang (en indiquant le bénéficiaire, le motif et une heure limite).

- La ressource passe automatiquement en **Réservé** : personne d'autre ne peut l'attribuer par erreur entre-temps.
- À l'arrivée du patient, un clic sur **Confirmer** transforme la réservation en occupation / utilisation réelle.
- Si le transfert est finalement orienté ailleurs, un clic sur **Annuler** remet immédiatement le lit, l'appareil ou les poches **en libre disponibilité**.

---

### Alertes & Seuils Être prévenu avant la rupture

La **cloche** située en haut à droite de l'écran affiche un badge rouge dès qu'une alerte requiert l'attention de l'équipe.

- La direction définit librement des **seuils de sécurité** adaptés à son hôpital : par exemple *« Avertissement si moins de 3 lits libres dans l'hôpital »* ou *« Alerte critique si moins de 3 poches de sang O- disponibles »*.
- Dès que la disponibilité passe sous ce seuil, une alerte apparaît **automatiquement en direct** dans la cloche de tous les postes de l'hôpital (sans envoyer de doublons inutiles tant que l'alerte n'a pas été traitée).
- Un membre de l'équipe peut ensuite marquer une alerte comme prise en compte (ou cliquer sur **Tout marquer comme lu**), ce qui garde la trace de qui a acquitté l'alerte et à quelle heure.

---

### Administration, confiance & ouverture

- **Gestion des comptes** : la direction crée et gère les accès de son personnel et peut désactiver un compte à tout moment.
- **Historique complet (Traçabilité)** : chaque action importante (changement d'état d'un lit, sortie de sang, réservation, modification d'un seuil) est enregistrée avec la date, l'heure et l'auteur, pour une transparence totale.
- **Confidentialité entre établissements** : chaque hôpital dispose de son propre espace isolé. Le personnel du *CHU National de Fann* ne peut jamais voir ni modifier les ressources de l'*Hôpital Régional de Thiès*.
- **Ouvert sur les logiciels existants de l'hôpital** : la plateforme est conçue pour échanger automatiquement avec les autres dossiers médicaux et logiciels hospitaliers déjà en place. Si un autre logiciel de l'hôpital libère un lit, l'écran se met à jour tout seul et un discret message informe l'équipe qu'une synchronisation externe vient d'avoir lieu sans double saisie.

---

## 4. Trois situations concrètes pour une démonstration en direct

Ces trois courtes histoires permettent de présenter la valeur de la solution en **2 minutes** devant un public ou un jury :

### Scénario 1 Une ambulance arrive aux Urgences *(10 secondes)*
1. Connectez-vous avec le profil **Cadre Infirmier (Moussa Ndiaye)**.
2. Ouvrez **Lits & Services**, filtrez sur *Réanimation Polyvalente* et repérez un lit **Libre**.
3. Cliquez sur **Réserver**, indiquez *« Transfert SAMU Détresse respiratoire »* et validez.
4. Sur un second écran ouvert en même temps (par exemple avec le profil **Régulation SAMU**, en lecture seule), le lit passe **instantanément** en **Réservé** sans toucher au clavier.
5. Ouvrez **Réservations** et cliquez sur **Confirmer** : le lit passe aussitôt en **Occupé**.

### Scénario 2 Éviter une pénurie de sang universel `O-`
1. Dans **Banque de Sang**, repérez le lot `O-` (déjà signalé proche de sa date limite à moins de 7 jours).
2. Ouvrez la **cloche** en haut à droite : une alerte **Critique** signale déjà que la réserve `O-` est sous le seuil minimum de sécurité fixé par l'hôpital.
3. Cliquez sur l'alerte pour l'acquitter : le compteur de la cloche se met à jour en direct et la prise en compte est tracée dans l'historique.

### Scénario 3 Coordonner deux hôpitaux en cas de saturation
1. Connectez-vous avec le profil **Supervision Nationale Admin Plateforme**.
2. En haut de l'écran, consultez le **CHU National de Fann (Dakar)**, puis basculez en un clic sur l'**Hôpital Régional de Thiès**.
3. En une seconde, toute l'interface affiche les lits, l'oxygène et le sang du second établissement, prouvant la capacité de coordination régionale tout en préservant l'indépendance de chaque hôpital.
