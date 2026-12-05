# factures-n8n

Un workflow n8n qui traite tout seul les factures reçues par mail : chaque pièce jointe PDF est lue par un LLM, vérifiée, puis ajoutée à un Google Sheet. Quand une facture pose problème (total faux, doublon, lecture impossible), la compta reçoit un mail d'alerte.

![Le workflow dans n8n](docs/workflow_n8n.png)

## Pourquoi n8n et Python ensemble

n8n est très pratique pour brancher des outils entre eux : boîte mail, Google Sheets, envoi de mails. En revanche, il est moins adapté à un traitement plus fin comme lire une facture, valider la réponse d'un modèle ou contrôler des montants. Ce traitement est donc confié à une petite API Python, qui reprend le moteur de mon projet [facture-extractor](https://github.com/DrissAC/facture-extractor). Chacun fait ce qu'il fait le mieux, et le client garde un workflow qu'il peut lire et modifier lui-même dans n8n.

## Ce que fait le workflow

1. **Nouveau mail** : la boîte dédiée aux factures est relevée en IMAP, seuls les mails non lus sont traités.
2. **Pièces jointes PDF** : chaque PDF devient un élément à part, avec l'expéditeur et la date du mail. Les autres pièces jointes (signatures, images) sont ignorées.
3. **Extraire la facture** : le PDF est envoyé à l'API, qui renvoie le fournisseur, le SIRET, le numéro, les dates, les montants et un statut. En cas d'échec réseau, n8n réessaie trois fois.
4. **Ajouter au Google Sheet** : une ligne par facture, avec son statut et ses remarques.
5. **Facture douteuse ?** : si le statut n'est pas « OK », un mail d'alerte part avec le détail du problème.

Le résultat, sur les 8 factures de démonstration de facture-extractor :

![Lignes ajoutées au Google Sheet](docs/resultat_sheet.png)

## Ce que vérifie l'API

Les mêmes contrôles que facture-extractor (HT + TVA = TTC, taux de TVA, dates, SIRET), plus un **registre des factures déjà reçues** : si la même facture (même fournisseur, même numéro) arrive une deuxième fois, même sous un autre nom de fichier ou des semaines plus tard, elle est signalée comme doublon. Le registre est un petit fichier SQLite conservé dans un volume Docker.

## Installation

Il faut Docker et une clé OpenAI (ou un modèle compatible, voir `.env.example`).

```bash
git clone https://github.com/DrissAC/factures-n8n.git
cd factures-n8n
cp .env.example .env        # puis mettre sa clé OpenAI dedans
docker compose up -d
```

n8n est alors accessible sur http://localhost:5678.

1. Dans n8n, importe `workflow/factures_automatiques.json` (menu ⋯ › Import from File).
2. Crée les identifiants : IMAP pour la boîte des factures, Google Sheets, et SMTP pour les alertes.
3. Dans **Ajouter au Google Sheet**, remplace l'ID du document par celui de ton tableur. Il doit contenir une feuille « Factures » avec ces en-têtes en première ligne : Reçue le, Expéditeur, Fichier, Statut, Fournisseur, SIRET, N° facture, Date facture, Échéance, HT, TVA, TTC, Remarques.
4. Dans **Alerter la compta**, mets les bonnes adresses.
5. Active le workflow.

Pour tester l'API seule :

```bash
curl -F "fichier=@ma_facture.pdf" http://localhost:8000/extraire
```

## Tests

```bash
pip install -r api/requirements.txt pytest httpx
PYTHONPATH=chemin/vers/facture-extractor:. pytest
```

Les tests de l'API tournent sans clé : le modèle y est simulé.

Le workflow lui-même a été testé dans n8n 2.50 avec une copie où la relève de mails est remplacée par la lecture d'un dossier, et Google Sheets et l'envoi de mails par des étapes vides, avec le modèle simulé. Les 8 factures traversent tout le workflow et les 2 factures douteuses déclenchent bien l'alerte. Le tableau ci-dessus vient de ce test.

## Organisation

```
api/
  app.py          API FastAPI : POST /extraire, GET /sante
  registre.py     registre SQLite des factures reçues (doublons)
  Dockerfile      installe facture-extractor depuis GitHub
workflow/
  factures_automatiques.json   le workflow n8n à importer
tests/
docker-compose.yml             n8n + API
```

## Limites et pistes

Les identifiants IMAP, Google et SMTP sont à créer dans n8n : ils ne peuvent pas être fournis avec le workflow. Pistes d'évolution : classer automatiquement les PDF dans Google Drive, envoyer les factures validées vers un logiciel comptable, ou ajouter une étape de validation humaine dans n8n pour les factures douteuses.

---

Projet réalisé par Driss Ait-Chaite, développeur freelance en automatisation et IA. Contact : [Malt](https://www.malt.fr/profile/drissaitchaite) · [LinkedIn](https://www.linkedin.com/in/drissaitchaite)
