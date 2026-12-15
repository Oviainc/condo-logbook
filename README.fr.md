# Condo Logbook : Carnet de Copropriété Tenu

![Condo Logbook](docs/banner.svg)

Un registre de carnet d'entretien de copropriété, d'étude
du fonds de prévoyance et d'attestation de vente pour les
syndicats de copropriété et leurs gestionnaires (idée
no 51 du programme d'idées de revenus d'OVIA). La mémoire
officielle d'un syndicat, le carnet d'entretien, l'étude
périodique du fonds de prévoyance et l'attestation dont
dépend chaque vente d'unité, est conservée aujourd'hui,
quand elle est conservée, dans des reliures, les boîtes
de réception des membres du conseil et le chiffrier d'un
gestionnaire, reconstruite à la main chaque fois qu'un
acheteur ou un notaire la demande. Le registre conserve
chaque travail, chaque mouvement de fonds et chaque fait
d'étude dans un seul dossier vivant par immeuble et
produit les deux artefacts dont le travail a besoin : un
**carnet daté** par immeuble (les travaux en ordre de
date avec leurs factures, entrepreneurs et garanties,
l'horloge de l'étude, les positions des fonds prouvées à
la date du registre) et une **attestation de vente**
assemblée à partir de ce registre en quelques minutes
(soldes des fonds, travaux majeurs prévus, contributions
spéciales votées, position en matière de litiges et
d'arrérages, état du carnet), chaque lacune étant nommée
dans le document lui-même.

Bibliothèque standard de Python seulement. Local
uniquement : des fichiers entrent, des fichiers sortent,
rien n'est envoyé nulle part et aucune plateforme de
gestion n'est appelée.

## Ce que le registre calcule

| Sortie | Règle |
|---|---|
| Carnet | Les travaux reconnus de l'immeuble, datés, en ordre de date, générés à partir du registre; totaux par catégorie (entretien, inspection, réparation, majeur) |
| Horloge de l'étude | Prochaine étude due à la date de la dernière étude plus les années du cycle tirées de la configuration; décompte par bandes à 90, 30 et 7 jours, bande la plus serrée seulement; une date d'échéance passée est en retard et nommée avec son nombre de jours |
| État de l'étude inconnu | Aucune date d'étude au dossier, ou une date sans cycle : le registre dit inconnu et ne devine jamais une date |
| Position des fonds | Par fonds (prévoyance, contingence) : contributions moins dépenses sur les dossiers conservés, prouvée à la date du registre |
| Aucun dossier | Un fonds sans dossier se lit aucun dossier et son solde reste inconnu; une activité nulle n'est jamais présentée comme une preuve |
| Suivi des contributions | Cotisations au fonds de prévoyance datées à l'intérieur de la période d'étude en cours, comptées contre les cotisations que l'horloge attend à ce jour (années complètes écoulées dans la période, plafonnées à la durée du cycle); un manque est signalé avec les deux nombres |
| Attestation de vente | Soldes des fonds, travaux majeurs prévus, contributions spéciales votées, position en matière de litiges et d'arrérages, état du carnet, assemblés par immeuble dans un document daté |
| Lacunes nommées | Chaque section de l'attestation que le registre ne peut pas prouver est listée sous Lacunes nommées dans l'attestation elle-même |

Discipline, documentée dans `condo_logbook/model.py` : un
travail dont la catégorie sort des quatre valeurs
documentées, et un mouvement dont le type de fonds ou le
genre sort des valeurs documentées, sont tenus à l'écart
du carnet et de chaque total et nommés comme non
reconnus, de sorte qu'une coquille dans la source ne peut
jamais devenir en silence un acte d'entretien ou un
mouvement de fonds. Les montants et les dates que la
source laisse en blanc restent inconnus : le dossier est
enregistré et compté, exclu des totaux en dollars, et le
nombre de dossiers à montant inconnu est imprimé pour que
la lacune reste visible. Les contributions spéciales et
les notes de litige sont reproduites telles quelles et ne
sont jamais analysées ni résumées par le registre.

## Format d'entrée

CSV des immeubles avec une ligne d'en-tête. Colonnes
requises :

```
building_id, syndicate_name, units, manager
```

CSV des travaux avec une ligne d'en-tête. Colonnes
requises :

```
work_id, building_id, date, category, description, cost,
contractor, invoice_ref, warranty_expiry
```

- `category` : `maintenance`, `inspection`, `repair` ou
  `major`
- `date`, `warranty_expiry` : AAAA-MM-JJ; en blanc là où
  la source n'en a pas
- `cost` : le coût facturé; en blanc là où il n'est pas
  au dossier

CSV des fonds avec une ligne d'en-tête. Colonnes
requises :

```
building_id, fund_type, date, kind, amount
```

- `fund_type` : `reserve` ou `contingency`
- `kind` : `contribution` ou `expenditure`

Configuration des études, en CSV ou en JSON, une entrée
par immeuble :

```
building_id, last_study_date, study_cycle_years,
planned_works, special_contributions, litigation_note,
arrears_total
```

- `planned_works` : entrées séparées par `;`, chaque
  entrée `description | année prévue | coût estimé`,
  l'année et le coût étant facultatifs par entrée. En
  JSON, une liste d'objets avec les clés `description`,
  `expected_year` et `estimated_cost`, ou une liste de
  chaînes dans la même forme d'entrée.
- La forme JSON accepte une liste d'objets avec les clés
  de configuration, un objet avec une liste `studies`, ou
  un objet associant chaque building_id à sa
  configuration.
- Un immeuble sans entrée d'étude, ou avec une date
  d'étude en blanc, se lit état de l'étude inconnu.

Les lignes des fichiers de travaux et de fonds sont
groupées par building_id, de sorte qu'un seul jeu de
fichiers porte tout le portefeuille d'un gestionnaire.
Les lignes qui nomment un building_id sans entrée dans
le fichier des immeubles sont orphelines : l'exécution
nomme leur nombre et elles n'entrent dans aucun carnet.

## Exécution

```
python -m condo_logbook samples/buildings-sample.csv samples/works-sample.csv samples/funds-sample.csv --studies samples/studies-sample.csv --out out --today 2026-12-13
python -m unittest discover -s tests -v
```

`--today` fixe la date à laquelle les décomptes d'étude
et les positions des fonds sont mesurés (par défaut : la
date réelle du jour). `--studies` peut être omis, auquel
cas l'état de l'étude de chaque immeuble se lit inconnu.
Par immeuble, l'exécution écrit
`logbook-<syndicate>-<date>.md`,
`logbook-<syndicate>-<date>.json` et
`attestation-<syndicate>-<date>.md` dans le répertoire de
sortie, et imprime une ligne de résumé par immeuble.

L'exemple de portefeuille est fictif d'un bout à l'autre :
trois syndicats construits pour exercer chaque règle (un
portefeuille entièrement à jour, un portefeuille dont
l'étude est en retard avec un manque de contributions
derrière, et un petit immeuble autogéré sans étude et
sans dossier de fonds au fichier, chaque lacune nommée).

## Limites honnêtes

- Entrée en CSV seulement. Il n'y a ni connecteur de
  plateforme de gestion, ni flux comptable, ni lecture
  automatique de documents dans cette version : le
  portefeuille arrive sous forme d'exportations ou de
  chiffriers enregistrés en CSV, et les faits d'étude
  arrivent sous forme de configuration.
- Le registre lit le portefeuille qui lui est donné. Un
  travail ou un mouvement de fonds absent de
  l'exportation est absent du carnet; une catégorie ou
  une date fausse dans la source passe telle quelle,
  sauf qu'une catégorie, un type de fonds ou un genre
  non reconnu est tenu à l'écart et nommé plutôt que
  deviné.
- Le registre assemble l'attestation et un gestionnaire
  seul la signe. L'attestation rapporte le registre tel
  qu'il se présente à sa date; ce n'est pas un avis
  juridique, et la question de savoir si elle satisfait
  une vente donnée appartient au gestionnaire et au
  notaire.
- Les positions des fonds prouvent une seule chose :
  l'arithmétique des dossiers conservés à la date du
  registre. Le registre ne fait aucun rapprochement avec
  les relevés bancaires, et un fonds sans dossier au
  fichier est rapporté exactement comme tel, jamais
  comme un zéro prouvé.
- Le suivi des contributions compte les cotisations
  contre l'horloge de l'étude, une cotisation attendue
  par année du cycle. Une étude qui suppose un autre
  calendrier est une couche ultérieure; le suivi énonce
  sa règle sur sa face.
- Le conseil, le vote et chaque décision de dépense
  restent aux administrateurs du syndicat, jamais au
  registre. Le registre conserve le dossier, compte les
  jours et assemble le papier, et ne prend aucune
  décision de son propre chef.
- Un jeu de fichiers, une exécution, une date de
  registre. La mise à jour continue, les vues par
  gestionnaire et les connecteurs de plateforme sont des
  couches ultérieures, nommées ici pour que la frontière
  de cette version soit nette.
