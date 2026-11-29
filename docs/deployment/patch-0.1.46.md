# Mise à jour 0.1.46 — Plus de blocage du ballon après l'arrêt « Objectif atteint »

Cette version contient aussi la correction de la [0.1.45](patch-0.1.45.md) (arrêt d'une voiture déjà pleine).

## Problème

Le 29 novembre, le ballon chauffait en heures creuses depuis 22 h 01.

1. À 22 h 34, il a atteint 55 °C : son propre thermostat a coupé la chauffe, puis SEM a envoyé l'arrêt « Objectif atteint ». Le ballon était donc déjà à 0 W au moment de l'ordre.
2. Dans ce cas, SEM confirme l'arrêt quand le cloud Ariston indique OFF, à condition que le compteur du réseau et celui du ballon soient lus ensemble. Le cloud a bien indiqué OFF à partir de 22 h 39.
3. Mais à chaque lecture de Home Assistant (une par seconde), SEM horodatait les 1 843 entités l'une après l'autre : le compteur du réseau paraissait lu quelques microsecondes « avant » celui du ballon, et SEM refusait cette lecture. L'arrêt n'a jamais été confirmé : à 22 h 45, SEM a affiché « Résultat de commande inconnu : vérification requise » et ne commandait plus le ballon.

## Changement

- Toutes les mesures d'une même lecture de Home Assistant portent désormais la même heure.
- L'arrêt d'un ballon déjà coupé par son thermostat est confirmé dès la lecture OFF suivante du cloud Ariston (au plus 5 minutes après).

Au premier démarrage de la 0.1.46, l'arrêt du ballon resté en attente est confirmé à la lecture Ariston suivante, et l'arrêt de la voiture au premier état reçu de la borne : les deux blocages se lèvent sans intervention.

## Portainer

Sauvegarder le volume /data comme habituellement, puis utiliser SEM_VERSION=0.1.46 ou ghcr.io/macorou/solar-energy-manager:0.1.46. Télécharger la nouvelle image et conserver le volume /data et les ports existants. Le schéma SQLite et les réglages ne changent pas.

**Retour en arrière :** la 0.1.45 ou la 0.1.44 démarrent avec le même volume, sans restauration.

En venant d'une version antérieure à la 0.1.34, suivre aussi la [note 0.1.34](patch-0.1.34.md) : sa sauvegarde est nécessaire pour un retour en arrière.

Aucune commande matérielle n'a été envoyée pendant le développement. Le diagnostic s'appuie uniquement sur la lecture des journaux de SEM et de l'historique Home Assistant. Les essais utilisent un stockage jetable et des données fictives ; aucun historique, accès ni réglage de l'installation réelle n'a été modifié par ces tests. Le comportement avec le vrai ballon n'est pas encore vérifié.
