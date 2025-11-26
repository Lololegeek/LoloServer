#!/usr/bin/env python3
"""
Script de test des dépendances pour LoloServer
"""

import sys

def test_imports():
    """Teste que toutes les dépendances sont installées"""
    
    print("🔍 Test des dépendances...\n")
    
    dependencies = {
        'psutil': 'Monitoring système',
        'PIL': 'Capture d\'écran (Pillow)',
        'pyautogui': 'Contrôle souris/clavier'
    }
    
    missing = []
    
    for module, description in dependencies.items():
        try:
            __import__(module)
            print(f"✅ {module:15} - {description}")
        except ImportError:
            print(f"❌ {module:15} - {description} - MANQUANT")
            missing.append(module)
    
    print()
    
    if missing:
        print("⚠️  Dépendances manquantes détectées !")
        print("\nInstallez-les avec :")
        print("pip install " + " ".join(missing))
        print("\nOu installez tout :")
        print("pip install -r requirements.txt")
        return False
    else:
        print("✅ Toutes les dépendances sont installées !")
        print("\nVous pouvez lancer LoloServer avec :")
        print("python main.py")
        return True

if __name__ == '__main__':
    success = test_imports()
    sys.exit(0 if success else 1)
