# 🔒 Sécurité - LoloServer

## ⚠️ AVERTISSEMENT IMPORTANT

LoloServer inclut une fonctionnalité de **contrôle à distance** qui permet de :
- Voir l'écran du PC
- Contrôler la souris et le clavier
- Exécuter des commandes

## 🚨 Risques de Sécurité

### Accès Non Autorisé
- **Toute personne** ayant accès à l'URL peut contrôler votre PC
- Pas d'authentification par défaut
- Pas de chiffrement des communications

### Données Sensibles
- L'écran est capturé et transmis en clair
- Les mots de passe tapés peuvent être interceptés
- Les fichiers uploadés ne sont pas chiffrés

## 🛡️ Recommandations de Sécurité

### 1. Réseau Local Uniquement
```bash
# NE PAS exposer sur Internet !
# Utilisez uniquement sur votre réseau local de confiance
```

### 2. Pare-feu
```bash
# Bloquez le port 8080 depuis l'extérieur
# Windows Firewall : Autoriser uniquement le réseau local
```

### 3. Surveillance
- Surveillez les connexions actives
- Vérifiez régulièrement les logs
- Fermez le serveur quand vous ne l'utilisez pas

### 4. Utilisation Responsable
- ✅ Utiliser sur votre réseau domestique
- ✅ Contrôler vos propres machines
- ✅ Fermer après utilisation
- ❌ NE PAS exposer sur Internet
- ❌ NE PAS utiliser sur des réseaux publics
- ❌ NE PAS laisser tourner H24

## 🔐 Améliorations Futures (TODO)

- [ ] Authentification par mot de passe
- [ ] Chiffrement HTTPS/TLS
- [ ] Limitation d'IP
- [ ] Logs d'accès détaillés
- [ ] Timeout de session
- [ ] Confirmation pour actions sensibles

## 📋 Checklist Avant Utilisation

- [ ] Je suis sur mon réseau local de confiance
- [ ] Mon pare-feu est configuré
- [ ] Je fermerai le serveur après utilisation
- [ ] Je ne partagerai pas l'URL publiquement
- [ ] Je surveille les connexions actives

## 🆘 En Cas de Problème

Si vous suspectez un accès non autorisé :

1. **Fermez immédiatement** le serveur (Ctrl+C)
2. **Changez vos mots de passe** importants
3. **Vérifiez** les processus en cours
4. **Scannez** votre système avec un antivirus

## 📞 Support

Pour toute question de sécurité, consultez :
- Documentation Python Security
- OWASP Top 10
- Bonnes pratiques de sécurité réseau

---

**Rappel** : Vous êtes responsable de l'utilisation de cet outil. Utilisez-le de manière éthique et légale.
