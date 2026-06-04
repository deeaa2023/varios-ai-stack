# Stack open source — équivalent VARIOS AI

Interface chat IA d'entreprise avec gouvernance, DLP et multi-modèles.

## Architecture

```
Utilisateurs → LibreChat (port 3080)
                    ↓
              aidlp DLP Proxy (port 8080)   ← filtre les données sensibles
                    ↓
              LiteLLM Gateway (port 4000)   ← routing, budgets, audit logs
                    ↓
         OpenAI / Anthropic / Azure / Ollama
```

## Prérequis

- Docker >= 24 et Docker Compose >= 2.20
- 4 Go de RAM minimum (8 Go recommandés)
- Ports disponibles : 3080, 4000, 8080

## Installation

### 1. Cloner / copier les fichiers

```bash
git clone <ce-repo> varios-ai-stack
cd varios-ai-stack
```

### 2. Configurer l'environnement

```bash
cp .env.example .env
```

Ouvrir `.env` et remplir au minimum :
- `MONGO_ROOT_PASSWORD`
- `POSTGRES_PASSWORD`
- `REDIS_PASSWORD`
- `LITELLM_MASTER_KEY` (ex: `sk-mon-enterprise-2024`)
- `JWT_SECRET` et `JWT_REFRESH_SECRET` (générer avec `openssl rand -hex 32`)
- `ADMIN_EMAIL`
- Au moins une clé API (`OPENAI_API_KEY` ou `ANTHROPIC_API_KEY`)

### 3. Démarrer la stack

```bash
docker compose up -d
```

Premier démarrage : 3-5 minutes (téléchargement des images + setup aidlp).

### 4. Créer le compte admin LibreChat

Ouvrir http://localhost:3080 et s'inscrire avec l'email défini dans `ADMIN_EMAIL`.
Le premier compte créé reçoit automatiquement les droits admin.

### 5. Accéder aux dashboards

| Interface | URL | Rôle |
|-----------|-----|------|
| Chat utilisateurs | http://localhost:3080 | Tous les utilisateurs |
| Panel admin LibreChat | http://localhost:3080/admin | Admins |
| Dashboard LiteLLM | http://localhost:4000/ui | Admins IT |
| Health DLP | http://localhost:8080/health | Monitoring |

## Gestion des utilisateurs (LibreChat admin)

Via http://localhost:3080/admin :
- Créer / suspendre des comptes
- Attribuer des rôles (user / admin)
- Voir les conversations

## Gestion des budgets et modèles (LiteLLM)

Via http://localhost:4000/ui :

**Créer une équipe avec budget :**
1. Teams → Create Team
2. Définir un nom (ex: "marketing")
3. Budget mensuel en USD
4. Modèles autorisés

**Créer une clé virtuelle par utilisateur :**
1. Virtual Keys → Create Key
2. Associer à une team
3. Donner la clé à l'utilisateur (ou configurer dans LibreChat)

**Voir les audit logs :**
1. Usage → Logs
2. Filtrer par user, modèle, date

## Configuration DLP (aidlp)

Editer `aidlp_config.yaml` pour ajuster :
- Les types de données sensibles détectés
- Le seuil de confiance
- Les langues analysées

Puis redémarrer le service :
```bash
docker compose restart aidlp
```

## Ajouter un modèle Ollama (local)

```bash
# Installer Ollama sur l'hôte
curl -fsSL https://ollama.ai/install.sh | sh
ollama pull llama3

# Le modèle "llama3-local" est déjà configuré dans litellm_config.yaml
```

## Arrêter la stack

```bash
docker compose down          # arrêt (données conservées)
docker compose down -v       # arrêt + suppression des volumes
```

## Mise à jour

```bash
docker compose pull
docker compose up -d
```

## Correspondance avec VARIOS AI

| VARIOS AI | Ce stack |
|-----------|----------|
| Interface utilisateur | LibreChat |
| Panel admin + RBAC | LibreChat Admin |
| DLP / protection données | aidlp proxy |
| Gateway multi-modèles | LiteLLM |
| Budgets par équipe | LiteLLM Teams |
| Audit logs | LiteLLM Usage Logs |
| SSO / IAM | LibreChat (SAML/OIDC configurable) |
| On-premise hosting | ✅ tout self-hosted |
