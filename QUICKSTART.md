# 🚀 Guide de Démarrage Rapide - LoloServer

## Installation en 3 étapes

### 1️⃣ Installer les dépendances
```bash
pip install -r requirements.txt
```

### 2️⃣ Tester l'installation
```bash
python test_dependencies.py
```

### 3️⃣ Lancer le serveur
```bash
python main.py
```

## 🎯 Premiers Pas

### Accéder à l'interface
Ouvrez votre navigateur :
- **Local** : http://localhost:8080
- **Depuis un autre PC** : http://[IP-du-serveur]:8080

### Créer votre premier conteneur

1. **Remplissez le formulaire** :
   - Nom : `test-python`
   - Commande : `python -m http.server 8001`
   - Setup : _(laisser vide)_

2. **Cliquez sur "Créer le conteneur"**

3. **Importez des fichiers** :
   - Cliquez sur "Fichiers"
   - Glissez-déposez vos fichiers

4. **Démarrez le conteneur** :
   - Cliquez sur "Démarrer"
   - Le voyant devient vert 🟢

### Tester le Contrôle à Distance

1. **Cliquez sur "🖥️ Prendre Contrôle"** en haut à droite

2. **Attendez** que l'écran s'affiche (quelques secondes)

3. **Testez** :
   - Cliquez sur l'écran → La souris bouge
   - Tapez sur votre clavier → Les touches sont transmises
   - Utilisez les boutons de raccourcis

4. **Retournez** au dashboard avec le bouton "← Retour"

## 📱 Contrôle depuis un autre appareil

### Depuis un autre PC sur le réseau

1. **Trouvez l'IP** du serveur :
   - Windows : `ipconfig`
   - Regardez "Adresse IPv4" (ex: 192.168.1.100)

2. **Ouvrez** sur l'autre PC :
   - http://192.168.1.100:8080

3. **Contrôlez** le PC serveur à distance !

### Depuis un smartphone/tablette

1. **Connectez-vous** au même WiFi

2. **Ouvrez** le navigateur mobile :
   - http://[IP-du-serveur]:8080/remote

3. **Contrôlez** avec votre doigt !

## 🎨 Exemples de Conteneurs

### Serveur Web Python
```
Nom: web-server
Commande: python -m http.server 8001
Setup: (vide)
```

### Application FastAPI
```
Nom: mon-api
Commande: uvicorn main:app --host 0.0.0.0 --port 8000
Setup: pip install fastapi uvicorn
```

### Script Node.js
```
Nom: node-app
Commande: node server.js
Setup: npm install
```

### Bot Discord
```
Nom: discord-bot
Commande: python bot.py
Setup: pip install discord.py
```

## 🛠️ Commandes Utiles

### Terminal Intégré
Utilisez le terminal en bas de la page pour :
```bash
# Voir les processus
tasklist

# Naviguer
cd mon_dossier
dir

# Tester une commande
python --version
```

### Raccourcis Clavier (Contrôle à Distance)
- **Ctrl+C** : Copier
- **Ctrl+V** : Coller
- **Alt+Tab** : Changer de fenêtre
- **Win** : Menu Démarrer
- **Esc** : Échapper

## ❓ Problèmes Courants

### Le conteneur s'arrête immédiatement
- ✅ Vérifiez que la commande est correcte
- ✅ Exécutez le setup d'abord
- ✅ Testez la commande dans le terminal

### L'écran ne s'affiche pas (Contrôle à Distance)
- ✅ Vérifiez que Pillow est installé : `pip install pillow`
- ✅ Rafraîchissez la page
- ✅ Vérifiez les permissions d'écran

### Impossible de se connecter depuis un autre PC
- ✅ Vérifiez que vous êtes sur le même réseau
- ✅ Désactivez temporairement le pare-feu
- ✅ Utilisez l'IP correcte (pas 127.0.0.1)

### PyAutoGUI ne fonctionne pas
- ✅ Windows : `pip install pyautogui`
- ✅ Redémarrez le serveur
- ✅ Vérifiez les permissions

## 🔒 Sécurité

⚠️ **IMPORTANT** : Lisez [SECURITE.md](SECURITE.md) avant d'utiliser le contrôle à distance !

- ✅ Utilisez uniquement sur réseau local de confiance
- ✅ Fermez le serveur après utilisation
- ❌ NE PAS exposer sur Internet

## 📚 Documentation Complète

- [README.md](README.md) - Documentation complète
- [SECURITE.md](SECURITE.md) - Guide de sécurité
- [requirements.txt](requirements.txt) - Dépendances

## 🎉 C'est Parti !

Vous êtes prêt à utiliser LoloServer ! Amusez-vous bien et utilisez-le de manière responsable.

**Astuce** : Gardez le terminal ouvert pour voir les logs en temps réel.
