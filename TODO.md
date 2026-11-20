# TODO

## Éditeur de flows

- [x] **Renommer un flow** : double-clic sur l'onglet (ou Ctrl+K → *Rename current flow tab*), Entrée ou
      clic ailleurs pour valider, Échap pour annuler. Enregistré au Deploy.
- [x] **Supprimer un flow** : clic droit sur l'onglet → *Delete…* (ou Ctrl+K → *Delete current flow tab…*).
      Une confirmation donne le nombre de nœuds et prévient si des raccourcis d'autres onglets utilisent
      un serveur de ce flow. Effectif au Deploy ; il reste toujours au moins un onglet.
- [x] **Position d'un nœud déposé** : le nœud apparaît centré sous la souris, quel que soit le zoom et même
      après un changement d'onglet. Corrigé au passage, même cause : les boutons de zoom, le collage à la
      position de la souris et Ctrl+K → *Go to node* après un changement d'onglet.
- [x] **Champs de type code** : les valeurs (payload de l'Inject, Change, Trigger, Switch, boutons du
      dashboard), les modèles `{{ }}` et les commandes Exec s'éditent comme du code, avec coloration.
- [x] **Masquer la palette** : bouton à côté du filtre ; une poignée au bord gauche du canevas la rouvre.
- [x] **Colonne de droite masquée complètement** : au bord droit du canevas restent Inspector, Console
      (avec le nombre de messages non lus) et Help. L'état des deux colonnes est retenu.
- [x] **Manage palette** : installer un nœud (.py) ou plusieurs (dépôt git), dupliquer un nœud existant
      pour le personnaliser, afficher / cacher des catégories.

