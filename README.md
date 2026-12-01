# Cap · Projets

Cap · Projets est une application collaborative de pilotage de projets et de tâches, en français. Elle propose cinq vues synchronisées sur les mêmes données : **Grille**, **Tableau**, **Calendrier**, **Chronologie (Gantt)** et **Graphiques**.

L’application utilise React + TypeScript + Vite pour l’interface, Django REST Framework pour l’API et PostgreSQL pour les données. En production, Gunicorn exécute Django, Nginx sert le build React et Caddy fournit HTTPS et transmet "/api/" et "/admin/" à l’API.

## Fonctionnalités livrées

- plans, membres, compartiments, étiquettes et tâches partagées ;
- tâches privées visibles uniquement par leur propriétaire ;
- « Ma journée » pour sélectionner les tâches à traiter aujourd’hui sans les déplacer de leur plan ;
- ajout de supports, checklist, commentaires et pièces jointes ;
- invitations, retrait d’accès, récupération de mot de passe et e-mails transactionnels ;
- tableau avec glisser-déposer et regroupement par compartiment, état, priorité ou responsable ;
- calendrier semaine/mois ;
- chronologie Gantt avec dépendances fin-début, conflits de dates, boutons "−"/"+" et export PDF via l’impression du navigateur ;
- graphiques d’état, compartiments, priorités et membres ;
- droits vérifiés côté API pour les plans, tâches, commentaires, fichiers et statistiques.

## Prérequis

- Docker Desktop avec le moteur Linux/WSL2 sous Windows, ou Docker Engine + Compose sous Ubuntu ;
- Node.js 22 et Python 3.13 uniquement pour le développement sans Docker ;
- un navigateur récent.

Les commandes Docker doivent être lancées depuis la racine du dépôt, là où se trouvent [compose.yml](./compose.yml) et [.env.example](./.env.example).

## Tester la version de production sous Windows

Cette procédure utilise la même stack que la production : PostgreSQL, Django/Gunicorn, build React/Nginx et Caddy.

"""powershell
Copy-Item .env.example .env
notepad .env
"""

Pour un test local, utiliser au minimum :

"""dotenv
SECRET_KEY=cle-locale-longue-et-aleatoire
DEBUG=0
DOMAIN=localhost
FRONTEND_URL=https://localhost
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://localhost
POSTGRES_DB=cap
POSTGRES_USER=cap
POSTGRES_PASSWORD=cap-local-password-change-me
DATABASE_URL=postgres://cap:cap-local-password-change-me@db:5432/cap
DEFAULT_FROM_EMAIL=Cap <noreply@localhost>
"""

Démarrer les conteneurs :

"""powershell
docker compose up -d --build
docker compose ps
"""

Ouvrir <https://localhost>. Caddy utilise un certificat local : acceptez l’avertissement du navigateur.

Arrêter et redémarrer sans perdre les données :

"""powershell
docker compose down
docker compose up -d
"""

Ne pas utiliser "docker compose down -v" sauf si vous voulez supprimer la base et les pièces jointes.

## Premier compte et données de démonstration

Créer le compte administrateur :

"""powershell
docker compose exec api python manage.py createsuperuser
"""

Le nom d’utilisateur créé est utilisé par les commandes de démonstration :

"""powershell
docker compose exec api python manage.py seed_demo VOTRE_IDENTIFIANT
"""

Cette commande crée le plan **Lancement d’une campagne**, ses compartiments, des membres, des tâches avec dates relatives, une tâche partagée, une tâche urgente en retard, une tâche terminée, une tâche à planifier et des dépendances Gantt.

Pour peupler une instance de test avec un portefeuille plus important :

"""powershell
docker compose exec api python manage.py seed_portfolio VOTRE_IDENTIFIANT
"""

"seed_portfolio" crée environ 40 projets avec leurs tâches, compartiments, étiquettes, responsables, checklists, commentaires, supports, pièces jointes, jalons et dépendances. Les commandes de seed sont prévues pour être relancées sans dupliquer les projets portant le même nom.

## Parcours de démonstration

1. Ouvrir **Mes plans** puis **Lancement d’une campagne**.
2. Dans **Tableau**, déplacer une carte entre deux compartiments.
3. Dans **Chronologie**, modifier une barre et vérifier la date dans Grille et Calendrier.
4. Dans **Graphiques**, cliquer sur un segment puis ouvrir une tâche.
5. Dans une fiche, tester responsables, supports, checklist, commentaire et pièce jointe.
6. Cliquer sur l’avatar pour modifier le profil.

## Configuration des e-mails

En local, laissez le backend console par défaut : les e-mails apparaissent dans les logs.

"""powershell
docker compose logs -f api
"""

Pour envoyer de vrais e-mails, ajouter dans ".env" :

"""dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.votre-fournisseur.example
EMAIL_PORT=587
EMAIL_HOST_USER=noreply@votre-domaine.example
EMAIL_HOST_PASSWORD=cle-ou-mot-de-passe-smtp
EMAIL_USE_TLS=1
DEFAULT_FROM_EMAIL=Cap <noreply@votre-domaine.example>
FRONTEND_URL=https://cap.votre-domaine.example
"""

Puis recréer l’API :

"""powershell
docker compose up -d --force-recreate api
docker compose exec api python manage.py send_test_email vous@example.com
"""

Les invitations, retraits d’accès, réinitialisations de mot de passe et confirmations de suppression utilisent cette configuration. Les mots de passe existants sont hachés : une nouvelle invitation à un compte existant génère un nouveau mot de passe temporaire.

Ne jamais committer ".env" ni les identifiants SMTP. Utiliser une clé SMTP dédiée lorsque le fournisseur le permet.

## Développement sans Docker

Démarrer PostgreSQL puis, dans un PowerShell :

"""powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DEBUG='1'
$env:DATABASE_URL='postgres://cap:VOTRE_MOT_DE_PASSE@localhost:5432/cap'
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
"""

Dans un second PowerShell :

"""powershell
cd frontend
npm install
npm run dev
"""

Ouvrir <http://localhost:5173>. Vite transmet les appels "/api/" à Django selon la configuration du projet.

Vérifications utiles :

"""powershell
cd backend
python manage.py test core
cd ..\frontend
npm run build
"""

## Déploiement Ubuntu ARM64 sur Oracle Cloud

Préparer une VM Ubuntu ARM64 avec une adresse publique et autoriser TCP 80/443 dans les règles réseau. Créer un enregistrement DNS A, par exemple "cap.example.com", qui pointe vers l’adresse IP de la VM.

Installer Docker :

"""bash
sudo apt update
sudo apt install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo \"$VERSION_CODENAME\") stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
"""

Déployer le dépôt :

"""bash
git clone URL_DU_DEPOT cap
cd cap
cp .env.example .env
nano .env
sudo docker compose up -d --build
sudo docker compose exec api python manage.py createsuperuser
sudo docker compose exec api python manage.py seed_demo VOTRE_IDENTIFIANT
"""

Dans ".env", renseigner notamment :

"""dotenv
DEBUG=0
DOMAIN=cap.example.com
FRONTEND_URL=https://cap.example.com
ALLOWED_HOSTS=cap.example.com
CSRF_TRUSTED_ORIGINS=https://cap.example.com
SECRET_KEY=cle-longue-et-aleatoire
POSTGRES_PASSWORD=mot-de-passe-fort
DATABASE_URL=postgres://cap:mot-de-passe-fort@db:5432/cap
"""

Caddy demande automatiquement le certificat HTTPS lorsque le domaine pointe vers la VM et que les ports 80/443 sont accessibles. PostgreSQL reste sur le réseau interne Docker et n’est pas publié sur Internet.

## Sauvegarde et restauration

Créer une sauvegarde de PostgreSQL et des fichiers :

"""bash
mkdir -p backup
sudo docker compose exec -T db pg_dump -U cap -d cap -Fc --file=/tmp/cap.dump
sudo docker compose cp db:/tmp/cap.dump ./backup/cap.dump
sudo docker compose cp api:/app/media ./backup/media
"""

Copier "backup/" vers un stockage externe.

Restaurer sur une instance compatible :

"""bash
sudo docker compose stop api
sudo docker compose cp ./backup/cap.dump db:/tmp/cap.dump
sudo docker compose exec -T db pg_restore -U cap -d cap --clean --if-exists /tmp/cap.dump
sudo docker compose cp ./backup/media/. api:/app/media/
sudo docker compose start api
"""

La restauration remplace les données de l’instance cible. Faire une sauvegarde avant toute restauration et vérifier ensuite une tâche, sa position, une pièce jointe et un téléchargement.

## Commandes de diagnostic

"""powershell
docker compose ps
docker compose logs --tail=100 api caddy
docker compose exec api python manage.py check
docker compose exec api python manage.py showmigrations
"""

Si la page ne s’ouvre pas, vérifier que les conteneurs "caddy", "web", "api" et "db" sont démarrés, puis ouvrir "https://localhost" et non "http://localhost:5173" pour tester la stack de production.

## Données persistantes et sécurité

Les volumes Docker PostgreSQL, médias et données Caddy persistent après "docker compose down" et le redémarrage des conteneurs. Les fichiers sensibles doivent rester dans ".env", qui ne doit pas être ajouté à Git. En production, utiliser un domaine réel, une clé secrète aléatoire, un mot de passe PostgreSQL fort et des identifiants SMTP dédiés.

## Évolutions possibles

- vue Personnes avec capacité en heures ;
- objectifs et jalons avancés ;
- chemin critique ;
- replanification automatique ;
- génération PDF serveur sans passer par la boîte d’impression du navigateur.
## Publier le projet sur GitHub

Le fichier `.env` contient des secrets et est exclu par `.gitignore`. Ne le renommer pas et ne le forcez pas avec `git add -f`. Seul `.env.example`, avec ses valeurs de démonstration, doit être publié.

1. Créer sur GitHub un dépôt vide, sans README, licence ni `.gitignore` généré. Remplacer `VOTRE_COMPTE` et `cap-projets` par les valeurs choisies.
2. Depuis PowerShell, dans la racine du projet :

```powershell
git init
git add .
git status
# Vérifier que .env, backend/media, frontend/node_modules et frontend/dist ne sont pas listés
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/VOTRE_COMPTE/cap-projets.git
git push -u origin main
```

GitHub peut demander une authentification. Utiliser GitHub CLI (`gh auth login`) ou un Personal Access Token à la place du mot de passe GitHub. Après chaque modification :

```powershell
git add .
git commit -m "Décrire la modification"
git push
```

Vérifier avant le premier commit que le fichier local est bien ignoré :

```powershell
git check-ignore -v .env
```

Si `.env` a déjà été publié par erreur, le supprimer de l’historique ne suffit pas : révoquer et remplacer immédiatement la clé Django, le mot de passe PostgreSQL et les identifiants SMTP concernés.
