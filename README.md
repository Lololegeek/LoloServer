# 🚀 LoloServer - Gestionnaire de Conteneurs + Contrôle à Distance

Gestionnaire de serveur Windows avec interface web pour gérer vos applications comme des conteneurs ET contrôler votre PC à distance !

## ✨ Fonctionnalités

### 🖥️ Contrôle à Distance (NOUVEAU!)
- **Partage d'écran en temps réel** - Voir l'écran du PC distant
- **Contrôle de la souris** - Clic gauche, droit, double-clic, scroll
- **Contrôle du clavier** - Touches, raccourcis (Ctrl+C, Alt+Tab, etc.)
- **Saisie de texte** - Taper du texte directement
- **Mode plein écran** - Immersion totale
- **Auto-refresh** - Mise à jour automatique de l'écran (500ms)

### 📦 Gestion des Conteneurs
- **Créer** des conteneurs avec commande de démarrage
- **Commande de setup** optionnelle (ex: `pip install -r requirements.txt`)
- **Modifier** les commandes d'un conteneur arrêté
- **Démarrer/Arrêter** les conteneurs
- **Supprimer** les conteneurs

### 📁 Gestion des Fichiers
- **Upload de fichiers** individuels (drag & drop ou sélection)
- **Upload de dossiers** complets via sélection
- **Import de dossiers** par chemin absolu (ex: `C:\Users\...\mon_projet`)
- Visualisation de tous les fichiers du conteneur

### 💻 Terminal Interactif
- Terminal Windows intégré dans l'interface
- Exécution de commandes en temps réel

### 📊 Monitoring Système
- Utilisation CPU, RAM, Disque
- État des processus en temps réel
- Logs des conteneurs

## 🎯 Utilisation

### Accès à l'interface
- **Dashboard principal** : http://localhost:8080
- **Contrôle à distance** : http://localhost:8080/remote
- **Depuis le réseau** : http://[votre-ip]:8080

### Contrôle à Distance

1. Cliquez sur **"🖥️ Prendre Contrôle"** en haut à droite
2. L'écran du PC s'affiche en temps réel
3. **Cliquez** sur l'écran pour contrôler la souris
4. **Tapez** sur votre clavier pour contrôler le PC
5. Utilisez les **boutons de raccourcis** (Ctrl+C, Alt+Tab, etc.)
6. **Tapez du texte** dans le champ prévu

**Fonctionnalités :**
- Clic gauche : Clic normal sur le canvas
- Clic droit : Clic droit sur le canvas
- Double-clic : Double-clic rapide
- Scroll : Molette de la souris sur le canvas
- Clavier : Toutes les touches sont transmises
- Raccourcis : Boutons prédéfinis pour les actions courantes

### Créer un Conteneur

1. **Nom** : Identifiant unique du conteneur
2. **Commande de démarrage** : `python app.py`, `npm start`, etc.
3. **Commande de setup** (optionnel) : `pip install -r requirements.txt`, `npm install`, etc.

### Importer des Fichiers

**Option 1 : Drag & Drop**
- Glissez vos fichiers dans la zone de dépôt

**Option 2 : Sélection de fichiers**
- Cliquez sur "📄 Fichiers" pour sélectionner des fichiers individuels

**Option 3 : Sélection de dossier**
- Cliquez sur "📁 Dossier" pour sélectionner un dossier complet

**Option 4 : Chemin absolu**
- Entrez le chemin complet : `C:\Users\VotreNom\Desktop\mon_projet`
- Cliquez sur "Importer le dossier"

### Workflow Typique

1. **Créer** un conteneur avec setup
2. **Importer** votre projet (dossier complet)
3. **Exécuter** le setup (installe les dépendances)
4. **Démarrer** le conteneur
5. **Monitorer** via l'interface

## 📝 Exemples

### Projet Python FastAPI
```
Nom: mon-api
Commande: uvicorn main:app --host 0.0.0.0 --port 8000
Setup: pip install -r requirements.txt
```

### Projet Node.js
```
Nom: mon-app-node
Commande: npm start
Setup: npm install
```

### Script Python Simple
```
Nom: mon-script
Commande: python script.py
Setup: (laisser vide)
```

## 🔧 Modification

Pour modifier un conteneur :
1. **Arrêtez-le** s'il tourne
2. Cliquez sur **"Modifier"**
3. Changez la commande ou le setup
4. Redémarrez

## 🛠️ Installation

### Dépendances
```bash
pip install -r requirements.txt
```

Ou manuellement :
```bash
pip install psutil pillow pyautogui
```

### Démarrage
```bash
python main.py
```

## 📌 Notes

- Les conteneurs sont stockés dans `loloserver_containers/`
- La configuration est sauvegardée dans `containers_config.json`
- Les processus sont maintenus en mémoire pour éviter l'arrêt automatique
- Le setup peut prendre du temps (timeout: 5 minutes)

## 🐛 Debugging

Si un conteneur s'arrête immédiatement :
1. Vérifiez que la commande est correcte
2. Vérifiez que les dépendances sont installées (exécutez le setup)
3. Vérifiez les chemins des fichiers
4. Utilisez le terminal pour tester manuellement

## 🎨 Interface

- **Vert** : Conteneur en cours d'exécution
- **Rouge** : Conteneur arrêté
- **Bleu** : Bouton "Fichiers"
- **Violet** : Bouton "Setup"
- **Indigo** : Bouton "Modifier"
