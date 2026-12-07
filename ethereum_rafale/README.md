# Rafale (RFL)

Rafale est un prototype de jeton ERC-20 pour les distributions récurrentes sur Ethereum.
Son offre fixe de 1 000 000 RFL est créée au déploiement et créditée à l'adresse
fournie au constructeur. Le contrat utilise 18 décimales.

`transferBatch(recipients, amounts)` débite le solde de l'appelant et règle jusqu'à 200
destinataires en une transaction. Chaque paiement émet un événement ERC-20 `Transfer`.
Si un paiement échoue, l'ensemble du lot est annulé. Les transferts individuels et les
autorisations ERC-20 restent disponibles.

## Reproduire les résultats

Depuis la racine du dépôt, avec Node.js 22.13 ou ultérieur et npm :

```powershell
cd ethereum_rafale
npm ci
npm test
```

`npm ci` installe les versions verrouillées des dépendances. `npm test` compile le
contrat, puis le déploie sur une chaîne Hardhat Ethereum L1 en mémoire, configurée
sur Prague. Les tests vérifient l'offre initiale, les transferts, la limite de lot et
l'annulation atomique. Le comparatif additionne le `gasUsed` des reçus pour des
virements distincts et le compare au reçu d'un lot. Chaque scénario utilise le même
montant par destinataire et des soldes destinataires initialement à zéro.

Le gain concerne les paiements groupés en RFL au niveau du contrat. Le réseau
facture le gaz en ETH. Le gaz d'un lot dépend notamment de sa taille et des soldes
des destinataires. Le prototype a été conçu pour des essais locaux.

[Standard ERC-20](https://eips.ethereum.org/EIPS/eip-20) ·
[Gaz et frais Ethereum](https://ethereum.org/developers/docs/gas/)
