# Mise à jour 0.1.45 — Plus de blocage quand on arrête une voiture déjà pleine

## Problème

Le 28 novembre, la voiture était pleine (100 %) depuis 11 h 32 et restait branchée. La borne attendait que la voiture redemande de la charge (« SuspendedEV », session ouverte, 0 W).

1. À 13 h 55, la limite de courant d'une phase du réseau a fait demander l'arrêt de la charge : SEM a fixé la limite de la borne à 0 A, et la borne l'a acceptée.
2. SEM ne validait un arrêt que si la borne passait en « suspendue par la borne » (SuspendedEVSE) ou fermait la session. Comme la voiture s'était déjà mise en pause d'elle-même, la borne a continué de répondre « SuspendedEV » toutes les 16 secondes.
3. L'arrêt n'a jamais été confirmé : SEM a affiché « Résultat de commande inconnu : vérification requise » jusqu'au soir et ne commandait plus la borne.

## Changement

- Un arrêt est aussi confirmé quand la borne indique, après l'ordre, que la voiture est en pause d'elle-même (SuspendedEV) et que la puissance de charge est nulle. La voiture ne consomme rien, et la limite à 0 A empêche une reprise.
- Si la voiture se remettait malgré tout à charger, SEM renverrait l'arrêt après une minute, puis fermerait la session si la borne l'ignorait encore (comportement inchangé).
- Un état « en pause » reçu avant l'ordre, une voiture qui consomme, ou un état « en charge » ou « Finishing » ne confirment toujours pas un arrêt.

Au premier démarrage de la 0.1.45, l'arrêt resté en attente depuis 13 h 55 est confirmé au premier état reçu de la borne : le blocage actuel se lève sans débrancher la voiture.

## Portainer

Sauvegarder le volume /data comme habituellement, puis utiliser SEM_VERSION=0.1.45 ou ghcr.io/macorou/solar-energy-manager:0.1.45. Télécharger la nouvelle image et conserver le volume /data et les ports existants. Le schéma SQLite et les réglages ne changent pas.

**Retour en arrière :** la 0.1.44 démarre avec le même volume, sans restauration.

En venant d'une version antérieure à la 0.1.34, suivre aussi la [note 0.1.34](patch-0.1.34.md) : sa sauvegarde est nécessaire pour un retour en arrière.

Aucune commande matérielle n'a été envoyée pendant le développement. Le diagnostic s'appuie uniquement sur la lecture des journaux de SEM et de l'historique Home Assistant. Les essais utilisent un stockage jetable et des données fictives ; aucun historique, accès ni réglage de l'installation réelle n'a été modifié par ces tests. Le comportement avec la vraie borne n'est pas encore vérifié.
