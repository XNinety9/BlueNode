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
