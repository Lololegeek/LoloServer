#!/usr/bin/env python3
"""
LoloServer - Gestionnaire de serveur Windows
Exécutez ce fichier et accédez à http://localhost:8080 depuis n'importe quel PC sur le réseau
"""

import os
import sys
import json
import subprocess
import threading
import time
import socket
import psutil
import select
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse, unquote
from io import BytesIO
import base64
import uuid
from PIL import ImageGrab
import pyautogui

# Configuration
PORT = 8080
CONTAINERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "loloserver_containers")
CONFIG_FILE = os.path.join(CONTAINERS_DIR, "containers_config.json")

# Créer le dossier des conteneurs
os.makedirs(CONTAINERS_DIR, exist_ok=True)

# Sessions de terminal
terminal_sessions = {}

class TerminalSession:
    def __init__(self):
        self.id = str(uuid.uuid4())
        self.process = None
        self.output_buffer = []
        self.lock = threading.Lock()
        self.start_process()
    
    def start_process(self):
        if sys.platform == "win32":
            self.process = subprocess.Popen(
                ["cmd.exe"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                shell=False,
                bufsize=0,
                universal_newlines=False
            )
        else:
            self.process = subprocess.Popen(
                ["/bin/bash"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                shell=False,
                bufsize=0,
                universal_newlines=False
            )
        
        # Thread pour lire la sortie
        threading.Thread(target=self._read_output, daemon=True).start()
    
    def _read_output(self):
        while True:
            try:
                if self.process.poll() is not None:
                    break
                
                # Lire la sortie caractère par caractère
                char = self.process.stdout.read(1)
                if char:
                    with self.lock:
                        self.output_buffer.append(char.decode('cp850', errors='replace'))
            except:
                break
    
    def send_command(self, command):
        if self.process and self.process.poll() is None:
            try:
                self.process.stdin.write((command + "\n").encode('cp850'))
                self.process.stdin.flush()
            except:
                pass
    
    def get_output(self):
        with self.lock:
            output = ''.join(self.output_buffer)
            self.output_buffer = []
            return output
    
    def is_alive(self):
        return self.process and self.process.poll() is None

class ContainerManager:
    def __init__(self):
        self.containers = {}
        self.processes = {}  # Garder les références aux processus
        self.load_config()
    
    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    self.containers = json.load(f)
            except:
                self.containers = {}
    
    def save_config(self):
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.containers, f, indent=2)
    
    def create_container(self, name, command, working_dir=None, setup_command=None):
        if name in self.containers:
            return {"success": False, "error": "Container already exists"}
        
        container_dir = os.path.join(CONTAINERS_DIR, name)
        os.makedirs(container_dir, exist_ok=True)
        
        if working_dir:
            full_working_dir = os.path.join(container_dir, working_dir)
            os.makedirs(full_working_dir, exist_ok=True)
        else:
            full_working_dir = container_dir
        
        self.containers[name] = {
            "name": name,
            "command": command,
            "setup_command": setup_command or "",
            "working_dir": full_working_dir,
            "status": "stopped",
            "pid": None,
            "created": time.time()
        }
        self.save_config()
        return {"success": True, "container": self.containers[name]}
    
    def update_container(self, name, command=None, setup_command=None):
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        container = self.containers[name]
        if container["status"] == "running":
            return {"success": False, "error": "Stop container before updating"}
        
        if command is not None:
            container["command"] = command
        if setup_command is not None:
            container["setup_command"] = setup_command
        
        self.save_config()
        return {"success": True, "container": container}
    
    def run_setup(self, name):
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        container = self.containers[name]
        setup_cmd = container.get("setup_command", "")
        
        if not setup_cmd:
            return {"success": False, "error": "No setup command defined"}
        
        try:
            result = subprocess.run(
                setup_cmd,
                cwd=container["working_dir"],
                shell=True,
                capture_output=True,
                text=True,
                timeout=300
            )
            return {
                "success": True,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "returncode": result.returncode
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def start_container(self, name):
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        container = self.containers[name]
        if container["status"] == "running":
            return {"success": False, "error": "Container already running"}
        
        try:
            # Démarrer le processus
            if sys.platform == "win32":
                process = subprocess.Popen(
                    container["command"],
                    cwd=container["working_dir"],
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                )
            else:
                process = subprocess.Popen(
                    container["command"],
                    cwd=container["working_dir"],
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            
            # IMPORTANT : Garder la référence au processus
            self.processes[name] = process
            
            container["status"] = "running"
            container["pid"] = process.pid
            container["started_at"] = time.time()
            self.save_config()
            return {"success": True, "pid": process.pid}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def stop_container(self, name):
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        container = self.containers[name]
        if container["status"] != "running" or not container["pid"]:
            return {"success": False, "error": "Container not running"}
        
        try:
            process = psutil.Process(container["pid"])
            for child in process.children(recursive=True):
                child.kill()
            process.kill()
            
            # Nettoyer la référence
            if name in self.processes:
                del self.processes[name]
            
            container["status"] = "stopped"
            container["pid"] = None
            self.save_config()
            return {"success": True}
        except Exception as e:
            # Nettoyer la référence même en cas d'erreur
            if name in self.processes:
                del self.processes[name]
            
            container["status"] = "stopped"
            container["pid"] = None
            self.save_config()
            return {"success": True, "warning": str(e)}
    
    def delete_container(self, name):
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        # Arrêter le conteneur s'il tourne
        if self.containers[name]["status"] == "running":
            self.stop_container(name)
        
        # Supprimer le dossier
        container_dir = os.path.join(CONTAINERS_DIR, name)
        try:
            import shutil
            if os.path.exists(container_dir):
                shutil.rmtree(container_dir)
        except:
            pass
        
        del self.containers[name]
        self.save_config()
        return {"success": True}
    
    def get_containers(self):
        # Vérifier l'état réel des processus
        for name, container in self.containers.items():
            if container["status"] == "running" and container["pid"]:
                try:
                    # Vérifier si le processus existe toujours
                    if name in self.processes:
                        returncode = self.processes[name].poll()
                        if returncode is not None:
                            # Le processus s'est terminé
                            container["status"] = "stopped"
                            container["pid"] = None
                            del self.processes[name]
                    else:
                        # Pas de référence, vérifier avec psutil
                        process = psutil.Process(container["pid"])
                        if not process.is_running():
                            container["status"] = "stopped"
                            container["pid"] = None
                except:
                    container["status"] = "stopped"
                    container["pid"] = None
                    if name in self.processes:
                        del self.processes[name]
        
        self.save_config()
        return list(self.containers.values())
    
    def get_container_files(self, name):
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        container_dir = os.path.join(CONTAINERS_DIR, name)
        files = []
        
        for root, dirs, filenames in os.walk(container_dir):
            for filename in filenames:
                if filename == "containers_config.json":
                    continue
                filepath = os.path.join(root, filename)
                relpath = os.path.relpath(filepath, container_dir)
                size = os.path.getsize(filepath)
                files.append({
                    "name": relpath,
                    "size": size,
                    "path": filepath
                })
        
        return {"success": True, "files": files}
    
    def upload_file(self, name, filename, content):
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        container_dir = os.path.join(CONTAINERS_DIR, name)
        filepath = os.path.join(container_dir, filename)
        
        # Créer les sous-dossiers si nécessaire
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        
        try:
            with open(filepath, 'wb') as f:
                f.write(content)
            return {"success": True, "path": filepath}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def upload_folder(self, name, folder_path):
        """Importer un dossier complet dans un container"""
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        if not os.path.exists(folder_path):
            return {"success": False, "error": "Folder not found"}
        
        container_dir = os.path.join(CONTAINERS_DIR, name)
        import shutil
        
        try:
            folder_name = os.path.basename(folder_path)
            dest_path = os.path.join(container_dir, folder_name)
            
            if os.path.exists(dest_path):
                shutil.rmtree(dest_path)
            
            shutil.copytree(folder_path, dest_path)
            return {"success": True, "path": dest_path}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_container_logs(self, name):
        """Récupérer les logs stdout/stderr d'un container"""
        if name not in self.containers:
            return {"success": False, "error": "Container not found"}
        
        if name not in self.processes:
            return {"success": False, "error": "No active process"}
        
        process = self.processes[name]
        try:
            # Lire stdout et stderr sans bloquer
            stdout = ""
            stderr = ""
            
            if process.stdout:
                import select
                if sys.platform == "win32":
                    # Windows ne supporte pas select sur les pipes
                    stdout = "Logs non disponibles sur Windows (utilisez docker logs)"
                else:
                    if select.select([process.stdout], [], [], 0)[0]:
                        stdout = process.stdout.read().decode('utf-8', errors='replace')
            
            if process.stderr:
                if sys.platform == "win32":
                    stderr = ""
                else:
                    if select.select([process.stderr], [], [], 0)[0]:
                        stderr = process.stderr.read().decode('utf-8', errors='replace')
            
            return {
                "success": True,
                "stdout": stdout,
                "stderr": stderr,
                "running": process.poll() is None
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

container_manager = ContainerManager()

def create_terminal_session():
    session = TerminalSession()
    terminal_sessions[session.id] = session
    return session.id

def get_terminal_session(session_id):
    if session_id not in terminal_sessions:
        return None
    session = terminal_sessions[session_id]
    if not session.is_alive():
        del terminal_sessions[session_id]
        return None
    return session

def get_system_info():
    cpu_percent = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    return {
        "hostname": socket.gethostname(),
        "platform": sys.platform,
        "cpu_percent": cpu_percent,
        "cpu_count": psutil.cpu_count(),
        "memory_total": memory.total,
        "memory_used": memory.used,
        "memory_percent": memory.percent,
        "disk_total": disk.total,
        "disk_used": disk.used,
        "disk_percent": disk.percent,
        "uptime": time.time() - psutil.boot_time()
    }

# Fonctions de contrôle à distance
def capture_screen():
    """Capture l'écran et retourne l'image en base64"""
    try:
        screenshot = ImageGrab.grab()
        # Redimensionner pour la performance
        screenshot = screenshot.resize((1280, 720))
        buffer = BytesIO()
        screenshot.save(buffer, format='JPEG', quality=60)
        img_str = base64.b64encode(buffer.getvalue()).decode()
        return {"success": True, "image": img_str}
    except Exception as e:
        return {"success": False, "error": str(e)}

def control_mouse(action, x=None, y=None, button='left'):
    """Contrôle la souris"""
    try:
        if action == 'move':
            pyautogui.moveTo(x, y)
        elif action == 'click':
            pyautogui.click(x, y, button=button)
        elif action == 'doubleclick':
            pyautogui.doubleClick(x, y)
        elif action == 'rightclick':
            pyautogui.rightClick(x, y)
        elif action == 'scroll':
            pyautogui.scroll(y)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

def control_keyboard(action, key=None, text=None):
    """Contrôle le clavier"""
    try:
        if action == 'press':
            pyautogui.press(key)
        elif action == 'hotkey':
            keys = key.split('+')
            pyautogui.hotkey(*keys)
        elif action == 'write':
            pyautogui.write(text)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

def execute_command(command):
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30
        )
        return {
            "success": True,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LoloServer - Gestionnaire de Serveur</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        @keyframes pulse-slow {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        .pulse-slow { animation: pulse-slow 2s ease-in-out infinite; }
        
        #terminalOutput {
            font-family: 'Courier New', monospace;
            white-space: pre-wrap;
            word-wrap: break-word;
        }
        
        .drag-over {
            border-color: #3b82f6 !important;
            background-color: rgba(59, 130, 246, 0.1) !important;
        }
        
        .file-item:hover {
            background-color: rgba(59, 130, 246, 0.1);
        }
    </style>
</head>
<body class="bg-gray-900 text-gray-100 min-h-screen">
    <div class="container mx-auto px-4 py-8 max-w-7xl">
        <header class="mb-8 flex justify-between items-center">
            <div>
                <h1 class="text-4xl font-bold mb-2 bg-gradient-to-r from-blue-400 to-purple-500 bg-clip-text text-transparent">
                    LoloServer
                </h1>
                <p class="text-gray-400">Gestionnaire de serveur Windows</p>
            </div>
            <a href="/remote" 
                class="bg-gradient-to-r from-red-600 to-pink-600 hover:from-red-700 hover:to-pink-700 px-6 py-3 rounded-lg font-bold text-lg shadow-lg transition transform hover:scale-105">
                🖥️ Prendre Contrôle
            </a>
        </header>

        <!-- Informations système -->
        <div class="bg-gray-800 rounded-lg p-6 mb-8 border border-gray-700">
            <h2 class="text-2xl font-bold mb-4 flex items-center">
                <span class="mr-2">📊</span> Informations Système
            </h2>
            <div id="systemInfo" class="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div class="bg-gray-700 p-4 rounded">
                    <div class="text-sm text-gray-400 mb-1">CPU</div>
                    <div class="text-2xl font-bold" id="cpuUsage">-</div>
                </div>
                <div class="bg-gray-700 p-4 rounded">
                    <div class="text-sm text-gray-400 mb-1">Mémoire</div>
                    <div class="text-2xl font-bold" id="memUsage">-</div>
                </div>
                <div class="bg-gray-700 p-4 rounded">
                    <div class="text-sm text-gray-400 mb-1">Disque</div>
                    <div class="text-2xl font-bold" id="diskUsage">-</div>
                </div>
            </div>
        </div>

        <!-- Terminal interactif -->
        <div class="bg-gray-800 rounded-lg p-6 mb-8 border border-gray-700">
            <h2 class="text-2xl font-bold mb-4 flex items-center">
                <span class="mr-2">💻</span> Terminal Interactif
            </h2>
            <div class="bg-black rounded p-4 mb-3">
                <div id="terminalOutput" class="text-green-400 text-sm h-96 overflow-auto mb-2"></div>
                <div class="flex gap-2">
                    <span class="text-green-400">></span>
                    <input type="text" id="terminalInput" 
                        class="flex-1 bg-transparent border-none text-green-400 focus:outline-none font-mono"
                        placeholder="Entrez une commande...">
                </div>
            </div>
            <button onclick="clearTerminal()" 
                class="bg-red-600 hover:bg-red-700 px-4 py-2 rounded text-sm font-semibold transition">
                Effacer le terminal
            </button>
        </div>

        <!-- Gestionnaire de conteneurs -->
        <div class="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <h2 class="text-2xl font-bold mb-4 flex items-center">
                <span class="mr-2">📦</span> Conteneurs
            </h2>
            
            <div class="mb-6 bg-gray-700 p-4 rounded">
                <h3 class="text-lg font-semibold mb-3">Créer un nouveau conteneur</h3>
                <div class="grid grid-cols-1 gap-3">
                    <input type="text" id="containerName" 
                        class="bg-gray-600 border border-gray-500 rounded px-4 py-2 text-white focus:outline-none focus:border-blue-500"
                        placeholder="Nom du conteneur">
                    <input type="text" id="containerCommand" 
                        class="bg-gray-600 border border-gray-500 rounded px-4 py-2 text-white focus:outline-none focus:border-blue-500"
                        placeholder="Commande de démarrage (ex: python server.py)">
                    <input type="text" id="containerSetupCommand" 
                        class="bg-gray-600 border border-gray-500 rounded px-4 py-2 text-white focus:outline-none focus:border-blue-500"
                        placeholder="Commande de setup (optionnel, ex: pip install -r requirements.txt)">
                </div>
                <button onclick="createContainer()" 
                    class="mt-3 bg-green-600 hover:bg-green-700 px-6 py-2 rounded font-semibold transition">
                    Créer le conteneur
                </button>
            </div>

            <div id="containersList" class="space-y-3">
                <!-- Les conteneurs seront affichés ici -->
            </div>
        </div>

        <!-- Modal pour les fichiers du conteneur -->
        <div id="filesModal" class="hidden fixed inset-0 bg-black bg-opacity-75 flex items-center justify-center z-50">
            <div class="bg-gray-800 rounded-lg p-6 max-w-4xl w-full mx-4 max-h-[80vh] overflow-auto">
                <div class="flex justify-between items-center mb-4">
                    <h3 class="text-2xl font-bold" id="modalTitle">Fichiers du conteneur</h3>
                    <button onclick="closeFilesModal()" class="text-gray-400 hover:text-white text-2xl">&times;</button>
                </div>
                
                <div class="mb-4 border-2 border-dashed border-gray-600 rounded-lg p-8 text-center transition" 
                     id="dropZone"
                     ondrop="handleDrop(event)" 
                     ondragover="handleDragOver(event)"
                     ondragleave="handleDragLeave(event)">
                    <p class="text-gray-400 mb-2">📁 Glissez-déposez vos fichiers ici</p>
                    <p class="text-sm text-gray-500">ou</p>
                    <div class="flex gap-2 justify-center mt-2">
                        <label class="bg-blue-600 hover:bg-blue-700 px-4 py-2 rounded cursor-pointer transition">
                            📄 Fichiers
                            <input type="file" id="fileInput" multiple class="hidden" onchange="handleFileSelect(event)">
                        </label>
                        <label class="bg-purple-600 hover:bg-purple-700 px-4 py-2 rounded cursor-pointer transition">
                            📁 Dossier
                            <input type="file" id="folderInput" webkitdirectory directory multiple class="hidden" onchange="handleFolderSelect(event)">
                        </label>
                    </div>
                    <div class="mt-3">
                        <input type="text" id="folderPathInput" 
                            class="bg-gray-600 border border-gray-500 rounded px-4 py-2 text-white text-sm w-full max-w-md"
                            placeholder="Ou chemin absolu du dossier (ex: C:\\Users\\...\\mon_projet)">
                        <button onclick="importFolderByPath()" 
                            class="mt-2 bg-green-600 hover:bg-green-700 px-4 py-2 rounded text-sm transition">
                            Importer le dossier
                        </button>
                    </div>
                </div>
                
                <div id="filesList" class="space-y-2">
                    <!-- Les fichiers seront affichés ici -->
                </div>
            </div>
        </div>
    </div>

    <script>
        let refreshInterval;
        let terminalSessionId = null;
        let terminalPollInterval = null;
        let currentContainer = null;

        function formatBytes(bytes) {
            if (bytes === 0) return '0 B';
            const k = 1024;
            const sizes = ['B', 'KB', 'MB', 'GB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return (bytes / Math.pow(k, i)).toFixed(2) + ' ' + sizes[i];
        }

        async function initTerminal() {
            try {
                const response = await fetch('/api/terminal/create', {method: 'POST'});
                const data = await response.json();
                terminalSessionId = data.session_id;
                
                // Démarrer le polling pour la sortie
                terminalPollInterval = setInterval(pollTerminalOutput, 200);
            } catch (e) {
                console.error('Error initializing terminal:', e);
            }
        }

        async function pollTerminalOutput() {
            if (!terminalSessionId) return;
            
            try {
                const response = await fetch(`/api/terminal/${terminalSessionId}/output`);
                const data = await response.json();
                
                if (data.output) {
                    const outputDiv = document.getElementById('terminalOutput');
                    outputDiv.textContent += data.output;
                    outputDiv.scrollTop = outputDiv.scrollHeight;
                }
            } catch (e) {
                console.error('Error polling terminal:', e);
            }
        }

        async function sendTerminalCommand(command) {
            if (!terminalSessionId) return;
            
            try {
                await fetch(`/api/terminal/${terminalSessionId}/input`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({command})
                });
            } catch (e) {
                console.error('Error sending command:', e);
            }
        }

        function clearTerminal() {
            document.getElementById('terminalOutput').textContent = '';
        }

        document.getElementById('terminalInput').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                const input = e.target;
                const command = input.value;
                if (command) {
                    sendTerminalCommand(command);
                    input.value = '';
                }
            }
        });

        async function refreshSystemInfo() {
            try {
                const response = await fetch('/api/system');
                const data = await response.json();
                
                document.getElementById('cpuUsage').textContent = data.cpu_percent.toFixed(1) + '%';
                document.getElementById('memUsage').textContent = 
                    formatBytes(data.memory_used) + ' / ' + formatBytes(data.memory_total);
                document.getElementById('diskUsage').textContent = data.disk_percent.toFixed(1) + '%';
            } catch (e) {
                console.error('Error refreshing system info:', e);
            }
        }

        async function createContainer() {
            const name = document.getElementById('containerName').value.trim();
            const command = document.getElementById('containerCommand').value.trim();
            const setupCommand = document.getElementById('containerSetupCommand').value.trim();
            
            if (!name || !command) {
                alert('Veuillez remplir au moins le nom et la commande');
                return;
            }
            
            try {
                const response = await fetch('/api/containers', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({name, command, setup_command: setupCommand})
                });
                const data = await response.json();
                
                if (data.success) {
                    document.getElementById('containerName').value = '';
                    document.getElementById('containerCommand').value = '';
                    document.getElementById('containerSetupCommand').value = '';
                    refreshContainers();
                } else {
                    alert('Erreur: ' + data.error);
                }
            } catch (e) {
                alert('Erreur réseau: ' + e.message);
            }
        }

        async function startContainer(name) {
            try {
                const response = await fetch(`/api/containers/${name}/start`, {method: 'POST'});
                const data = await response.json();
                if (!data.success) alert('Erreur: ' + data.error);
                refreshContainers();
            } catch (e) {
                alert('Erreur: ' + e.message);
            }
        }

        async function stopContainer(name) {
            try {
                const response = await fetch(`/api/containers/${name}/stop`, {method: 'POST'});
                refreshContainers();
            } catch (e) {
                alert('Erreur: ' + e.message);
            }
        }

        async function deleteContainer(name) {
            if (!confirm('Êtes-vous sûr de vouloir supprimer ce conteneur ?')) return;
            
            try {
                const response = await fetch(`/api/containers/${name}`, {method: 'DELETE'});
                refreshContainers();
            } catch (e) {
                alert('Erreur: ' + e.message);
            }
        }

        async function editContainer(name, currentCmd, currentSetup) {
            const newCmd = prompt('Nouvelle commande de démarrage:', currentCmd);
            if (newCmd === null) return;
            
            const newSetup = prompt('Nouvelle commande de setup (laisser vide pour aucune):', currentSetup);
            if (newSetup === null) return;
            
            try {
                const response = await fetch(`/api/containers/${name}/update`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        command: newCmd || undefined,
                        setup_command: newSetup || undefined
                    })
                });
                const data = await response.json();
                
                if (data.success) {
                    refreshContainers();
                } else {
                    alert('Erreur: ' + data.error);
                }
            } catch (e) {
                alert('Erreur: ' + e.message);
            }
        }

        async function runSetup(name) {
            if (!confirm('Exécuter la commande de setup ? Cela peut prendre du temps.')) return;
            
            try {
                const response = await fetch(`/api/containers/${name}/setup`, {method: 'POST'});
                const data = await response.json();
                
                if (data.success) {
                    alert('Setup terminé !\\n\\nStdout:\\n' + data.stdout + '\\n\\nStderr:\\n' + data.stderr);
                } else {
                    alert('Erreur: ' + data.error);
                }
            } catch (e) {
                alert('Erreur: ' + e.message);
            }
        }

        async function showContainerFiles(name) {
            currentContainer = name;
            document.getElementById('modalTitle').textContent = `Fichiers de ${name}`;
            document.getElementById('filesModal').classList.remove('hidden');
            await refreshFilesList();
        }

        function closeFilesModal() {
            document.getElementById('filesModal').classList.add('hidden');
            currentContainer = null;
        }

        async function refreshFilesList() {
            if (!currentContainer) return;
            
            try {
                const response = await fetch(`/api/containers/${currentContainer}/files`);
                const data = await response.json();
                
                const filesList = document.getElementById('filesList');
                
                if (!data.success || data.files.length === 0) {
                    filesList.innerHTML = '<div class="text-gray-400 text-center py-4">Aucun fichier</div>';
                    return;
                }
                
                filesList.innerHTML = data.files.map(f => `
                    <div class="file-item bg-gray-700 p-3 rounded flex justify-between items-center">
                        <div>
                            <div class="font-semibold">${f.name}</div>
                            <div class="text-sm text-gray-400">${formatBytes(f.size)}</div>
                        </div>
                    </div>
                `).join('');
            } catch (e) {
                console.error('Error refreshing files:', e);
            }
        }

        function handleDragOver(e) {
            e.preventDefault();
            e.stopPropagation();
            document.getElementById('dropZone').classList.add('drag-over');
        }

        function handleDragLeave(e) {
            e.preventDefault();
            e.stopPropagation();
            document.getElementById('dropZone').classList.remove('drag-over');
        }

        async function handleDrop(e) {
            e.preventDefault();
            e.stopPropagation();
            document.getElementById('dropZone').classList.remove('drag-over');
            
            const files = e.dataTransfer.files;
            await uploadFiles(files);
        }

        async function handleFileSelect(e) {
            const files = e.target.files;
            await uploadFiles(files);
            e.target.value = '';
        }

        async function handleFolderSelect(e) {
            const files = e.target.files;
            await uploadFiles(files);
            e.target.value = '';
        }

        async function importFolderByPath() {
            if (!currentContainer) return;
            
            const folderPath = document.getElementById('folderPathInput').value.trim();
            if (!folderPath) {
                alert('Veuillez entrer un chemin de dossier');
                return;
            }
            
            try {
                const response = await fetch(`/api/containers/${currentContainer}/upload-folder`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({folder_path: folderPath})
                });
                const data = await response.json();
                
                if (data.success) {
                    alert('Dossier importé avec succès !');
                    document.getElementById('folderPathInput').value = '';
                    await refreshFilesList();
                } else {
                    alert('Erreur: ' + data.error);
                }
            } catch (e) {
                alert('Erreur réseau: ' + e.message);
            }
        }

        async function uploadFiles(files) {
            if (!currentContainer || files.length === 0) return;
            
            for (let file of files) {
                const formData = new FormData();
                formData.append('file', file);
                
                try {
                    const response = await fetch(`/api/containers/${currentContainer}/upload`, {
                        method: 'POST',
                        body: formData
                    });
                    const data = await response.json();
                    
                    if (!data.success) {
                        alert(`Erreur lors de l'upload de ${file.name}: ${data.error}`);
                    }
                } catch (e) {
                    alert(`Erreur réseau pour ${file.name}: ${e.message}`);
                }
            }
            
            await refreshFilesList();
        }

        async function refreshContainers() {
            try {
                const response = await fetch('/api/containers');
                const containers = await response.json();
                
                const list = document.getElementById('containersList');
                
                if (containers.length === 0) {
                    list.innerHTML = '<div class="text-gray-400 text-center py-8">Aucun conteneur créé</div>';
                    return;
                }
                
                list.innerHTML = containers.map(c => `
                    <div class="bg-gray-700 p-4 rounded">
                        <div class="flex items-center justify-between mb-3">
                            <div class="flex-1">
                                <div class="flex items-center gap-3">
                                    <div class="w-3 h-3 rounded-full ${c.status === 'running' ? 'bg-green-500 pulse-slow' : 'bg-red-500'}"></div>
                                    <span class="font-semibold text-lg">${c.name}</span>
                                    <span class="text-sm text-gray-400">${c.status === 'running' ? '(PID: ' + c.pid + ')' : '(Arrêté)'}</span>
                                </div>
                                <div class="text-sm text-gray-300 mt-1 font-mono" id="cmd-${c.name}">${c.command}</div>
                                ${c.setup_command ? `<div class="text-xs text-blue-400 mt-1">Setup: ${c.setup_command}</div>` : ''}
                                <div class="text-xs text-gray-500 mt-1">${c.working_dir}</div>
                            </div>
                        </div>
                        <div class="flex gap-2 flex-wrap">
                            ${c.status === 'running' 
                                ? `<button onclick="stopContainer('${c.name}')" class="bg-yellow-600 hover:bg-yellow-700 px-4 py-2 rounded font-semibold transition">Arrêter</button>`
                                : `<button onclick="startContainer('${c.name}')" class="bg-green-600 hover:bg-green-700 px-4 py-2 rounded font-semibold transition">Démarrer</button>`
                            }
                            ${c.setup_command && c.status !== 'running' 
                                ? `<button onclick="runSetup('${c.name}')" class="bg-purple-600 hover:bg-purple-700 px-4 py-2 rounded font-semibold transition">Setup</button>`
                                : ''
                            }
                            <button onclick="showContainerFiles('${c.name}')" 
                                class="bg-blue-600 hover:bg-blue-700 px-4 py-2 rounded font-semibold transition">Fichiers</button>
                            <button onclick="editContainer('${c.name}', '${c.command}', '${c.setup_command || ''}')" 
                                class="bg-indigo-600 hover:bg-indigo-700 px-4 py-2 rounded font-semibold transition">Modifier</button>
                            <button onclick="deleteContainer('${c.name}')" 
                                class="bg-red-600 hover:bg-red-700 px-4 py-2 rounded font-semibold transition">Supprimer</button>
                        </div>
                    </div>
                `).join('');
            } catch (e) {
                console.error('Error refreshing containers:', e);
            }
        }

        // Initialisation
        initTerminal();
        refreshSystemInfo();
        refreshContainers();
        refreshInterval = setInterval(() => {
            refreshSystemInfo();
            refreshContainers();
        }, 3000);
    </script>
</body>
</html>"""

REMOTE_CONTROL_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Contrôle à Distance - LoloServer</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        body { margin: 0; overflow: hidden; }
        #screenCanvas {
            cursor: crosshair;
            max-width: 100%;
            max-height: calc(100vh - 120px);
            border: 2px solid #3b82f6;
        }
        .control-btn {
            transition: all 0.2s;
        }
        .control-btn:active {
            transform: scale(0.95);
        }
    </style>
</head>
<body class="bg-gray-900 text-gray-100">
    <div class="flex flex-col h-screen">
        <!-- Header -->
        <div class="bg-gray-800 border-b border-gray-700 p-4 flex justify-between items-center">
            <div class="flex items-center gap-4">
                <a href="/" class="bg-gray-700 hover:bg-gray-600 px-4 py-2 rounded transition">
                    ← Retour
                </a>
                <h1 class="text-2xl font-bold">🖥️ Contrôle à Distance</h1>
                <div id="status" class="text-sm">
                    <span class="inline-block w-3 h-3 rounded-full bg-green-500 animate-pulse"></span>
                    <span class="ml-2">Connecté</span>
                </div>
            </div>
            <div class="flex gap-2">
                <button onclick="toggleFullscreen()" class="control-btn bg-blue-600 hover:bg-blue-700 px-4 py-2 rounded">
                    🖼️ Plein écran
                </button>
                <button onclick="refreshScreen()" class="control-btn bg-green-600 hover:bg-green-700 px-4 py-2 rounded">
                    🔄 Rafraîchir
                </button>
            </div>
        </div>

        <!-- Screen Display -->
        <div class="flex-1 flex items-center justify-center bg-black p-4 overflow-auto">
            <canvas id="screenCanvas"></canvas>
        </div>

        <!-- Controls -->
        <div class="bg-gray-800 border-t border-gray-700 p-3">
            <div class="flex gap-2 items-center justify-center flex-wrap">
                <div class="flex gap-1">
                    <button onclick="sendKey('ctrl+c')" class="control-btn bg-purple-600 hover:bg-purple-700 px-3 py-2 rounded text-sm">
                        Ctrl+C
                    </button>
                    <button onclick="sendKey('ctrl+v')" class="control-btn bg-purple-600 hover:bg-purple-700 px-3 py-2 rounded text-sm">
                        Ctrl+V
                    </button>
                    <button onclick="sendKey('ctrl+z')" class="control-btn bg-purple-600 hover:bg-purple-700 px-3 py-2 rounded text-sm">
                        Ctrl+Z
                    </button>
                </div>
                <div class="flex gap-1">
                    <button onclick="sendKey('alt+tab')" class="control-btn bg-indigo-600 hover:bg-indigo-700 px-3 py-2 rounded text-sm">
                        Alt+Tab
                    </button>
                    <button onclick="sendKey('win')" class="control-btn bg-indigo-600 hover:bg-indigo-700 px-3 py-2 rounded text-sm">
                        Windows
                    </button>
                </div>
                <div class="flex gap-1">
                    <button onclick="sendKey('enter')" class="control-btn bg-green-600 hover:bg-green-700 px-3 py-2 rounded text-sm">
                        Enter
                    </button>
                    <button onclick="sendKey('escape')" class="control-btn bg-red-600 hover:bg-red-700 px-3 py-2 rounded text-sm">
                        Esc
                    </button>
                    <button onclick="sendKey('backspace')" class="control-btn bg-yellow-600 hover:bg-yellow-700 px-3 py-2 rounded text-sm">
                        ⌫
                    </button>
                </div>
                <input type="text" id="textInput" placeholder="Taper du texte..." 
                    class="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-sm w-64"
                    onkeypress="handleTextInput(event)">
                <label class="flex items-center gap-2 text-sm">
                    <input type="checkbox" id="autoRefresh" onchange="toggleAutoRefresh()" checked>
                    Auto-refresh (500ms)
                </label>
            </div>
        </div>
    </div>

    <script>
        const canvas = document.getElementById('screenCanvas');
        const ctx = canvas.getContext('2d');
        let autoRefreshInterval = null;
        let screenWidth = 1920;
        let screenHeight = 1080;

        // Capture et affichage de l'écran
        async function refreshScreen() {
            try {
                const response = await fetch('/api/remote/screen');
                const data = await response.json();
                
                if (data.success) {
                    const img = new Image();
                    img.onload = function() {
                        canvas.width = img.width;
                        canvas.height = img.height;
                        screenWidth = img.width;
                        screenHeight = img.height;
                        ctx.drawImage(img, 0, 0);
                    };
                    img.src = 'data:image/jpeg;base64,' + data.image;
                }
            } catch (e) {
                console.error('Erreur refresh:', e);
            }
        }

        // Gestion de la souris
        canvas.addEventListener('click', async (e) => {
            const rect = canvas.getBoundingClientRect();
            const x = Math.floor((e.clientX - rect.left) * (screenWidth / rect.width));
            const y = Math.floor((e.clientY - rect.top) * (screenHeight / rect.height));
            
            await fetch('/api/remote/mouse', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: 'click', x, y, button: 'left'})
            });
            
            setTimeout(refreshScreen, 100);
        });

        canvas.addEventListener('contextmenu', async (e) => {
            e.preventDefault();
            const rect = canvas.getBoundingClientRect();
            const x = Math.floor((e.clientX - rect.left) * (screenWidth / rect.width));
            const y = Math.floor((e.clientY - rect.top) * (screenHeight / rect.height));
            
            await fetch('/api/remote/mouse', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: 'rightclick', x, y})
            });
            
            setTimeout(refreshScreen, 100);
        });

        canvas.addEventListener('dblclick', async (e) => {
            const rect = canvas.getBoundingClientRect();
            const x = Math.floor((e.clientX - rect.left) * (screenWidth / rect.width));
            const y = Math.floor((e.clientY - rect.top) * (screenHeight / rect.height));
            
            await fetch('/api/remote/mouse', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: 'doubleclick', x, y})
            });
            
            setTimeout(refreshScreen, 100);
        });

        // Gestion du clavier
        async function sendKey(key) {
            await fetch('/api/remote/keyboard', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: 'hotkey', key})
            });
            setTimeout(refreshScreen, 100);
        }

        function handleTextInput(e) {
            if (e.key === 'Enter') {
                const text = e.target.value;
                if (text) {
                    fetch('/api/remote/keyboard', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({action: 'write', text})
                    });
                    e.target.value = '';
                    setTimeout(refreshScreen, 100);
                }
            }
        }

        // Gestion du scroll
        canvas.addEventListener('wheel', async (e) => {
            e.preventDefault();
            const scrollAmount = e.deltaY > 0 ? -3 : 3;
            
            await fetch('/api/remote/mouse', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: 'scroll', y: scrollAmount})
            });
            
            setTimeout(refreshScreen, 100);
        });

        // Auto-refresh
        function toggleAutoRefresh() {
            const checkbox = document.getElementById('autoRefresh');
            if (checkbox.checked) {
                autoRefreshInterval = setInterval(refreshScreen, 500);
            } else {
                if (autoRefreshInterval) {
                    clearInterval(autoRefreshInterval);
                    autoRefreshInterval = null;
                }
            }
        }

        // Plein écran
        function toggleFullscreen() {
            if (!document.fullscreenElement) {
                document.documentElement.requestFullscreen();
            } else {
                document.exitFullscreen();
            }
        }

        // Gestion du clavier global
        document.addEventListener('keydown', async (e) => {
            // Ignorer si on tape dans l'input
            if (e.target.id === 'textInput') return;
            
            e.preventDefault();
            
            let key = e.key.toLowerCase();
            if (e.ctrlKey && e.key !== 'Control') key = 'ctrl+' + key;
            if (e.altKey && e.key !== 'Alt') key = 'alt+' + key;
            if (e.shiftKey && e.key !== 'Shift') key = 'shift+' + key;
            
            await fetch('/api/remote/keyboard', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: 'press', key: e.key})
            });
            
            setTimeout(refreshScreen, 50);
        });

        // Initialisation
        refreshScreen();
        toggleAutoRefresh();
    </script>
</body>
</html>"""

class ServerHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Afficher les logs
        print(f"[{self.address_string()}] {format % args}")
    
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_TEMPLATE.encode('utf-8'))
        
        elif self.path == '/remote':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(REMOTE_CONTROL_TEMPLATE.encode('utf-8'))
        
        elif self.path == '/api/remote/screen':
            result = capture_screen()
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path == '/api/system':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(get_system_info()).encode())
        
        elif self.path == '/api/containers':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(container_manager.get_containers()).encode())
        
        elif self.path.startswith('/api/containers/') and '/files' in self.path:
            name = self.path.split('/')[-2]
            result = container_manager.get_container_files(name)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path.startswith('/api/terminal/') and '/output' in self.path:
            session_id = self.path.split('/')[-2]
            session = get_terminal_session(session_id)
            if session:
                output = session.get_output()
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"output": output}).encode())
            else:
                self.send_error(404)
        
        else:
            self.send_error(404)
    
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        
        if self.path == '/api/remote/mouse':
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                data = json.loads(body)
            except:
                data = {}
            
            result = control_mouse(
                data.get('action'),
                data.get('x'),
                data.get('y'),
                data.get('button', 'left')
            )
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path == '/api/remote/keyboard':
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                data = json.loads(body)
            except:
                data = {}
            
            result = control_keyboard(
                data.get('action'),
                data.get('key'),
                data.get('text')
            )
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        
            session_id = create_terminal_session()
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"session_id": session_id}).encode())
        
        elif self.path.startswith('/api/terminal/') and '/input' in self.path:
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                data = json.loads(body)
            except:
                data = {}
            
            session_id = self.path.split('/')[-2]
            session = get_terminal_session(session_id)
            if session:
                session.send_command(data.get('command', ''))
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"success": True}).encode())
            else:
                self.send_error(404)
        
        elif self.path.startswith('/api/containers/') and '/upload' in self.path:
            # Gérer l'upload de fichiers
            name = self.path.split('/')[-2]
            
            content_type = self.headers.get('Content-Type', '')
            if 'multipart/form-data' not in content_type:
                self.send_error(400)
                return
            
            # Parser le multipart/form-data
            boundary = content_type.split('boundary=')[-1].encode()
            body = self.rfile.read(content_length)
            
            # Extraire le fichier
            parts = body.split(b'--' + boundary)
            for part in parts:
                if b'filename=' in part:
                    # Extraire le nom du fichier
                    filename_start = part.find(b'filename="') + len(b'filename="')
                    filename_end = part.find(b'"', filename_start)
                    filename = part[filename_start:filename_end].decode('utf-8')
                    
                    # Extraire le contenu
                    content_start = part.find(b'\r\n\r\n') + 4
                    content_end = part.rfind(b'\r\n')
                    file_content = part[content_start:content_end]
                    
                    result = container_manager.upload_file(name, filename, file_content)
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps(result).encode())
                    return
            
            self.send_error(400)
        
        elif self.path == '/api/containers':
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                data = json.loads(body)
            except:
                data = {}
            
            result = container_manager.create_container(
                data.get('name', ''),
                data.get('command', ''),
                data.get('working_dir'),
                data.get('setup_command')
            )
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path.startswith('/api/containers/') and self.path.endswith('/update'):
            name = self.path.split('/')[-2]
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                data = json.loads(body)
            except:
                data = {}
            
            result = container_manager.update_container(
                name,
                data.get('command'),
                data.get('setup_command')
            )
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path.startswith('/api/containers/') and self.path.endswith('/setup'):
            name = self.path.split('/')[-2]
            result = container_manager.run_setup(name)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path.startswith('/api/containers/') and self.path.endswith('/upload-folder'):
            name = self.path.split('/')[-2]
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                data = json.loads(body)
            except:
                data = {}
            
            folder_path = data.get('folder_path', '')
            result = container_manager.upload_folder(name, folder_path)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path.startswith('/api/containers/') and self.path.endswith('/start'):
            name = self.path.split('/')[-2]
            result = container_manager.start_container(name)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        elif self.path.startswith('/api/containers/') and self.path.endswith('/stop'):
            name = self.path.split('/')[-2]
            result = container_manager.stop_container(name)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        
        else:
            self.send_error(404)
    
    def do_DELETE(self):
        if self.path.startswith('/api/containers/'):
            name = self.path.split('/')[-1]
            result = container_manager.delete_container(name)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        else:
            self.send_error(404)

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

if __name__ == '__main__':
    try:
        local_ip = get_local_ip()
        server = HTTPServer(('0.0.0.0', PORT), ServerHandler)
        
        print("=" * 60)
        print("🚀 LoloServer démarré !")
        print("=" * 60)
        print(f"\n📍 Accès local:    http://localhost:{PORT}")
        print(f"🌐 Accès réseau:   http://{local_ip}:{PORT}")
        print(f"\n📁 Dossier conteneurs: {CONTAINERS_DIR}")
        print("\n⚠️  Pour arrêter le serveur: Ctrl+C")
        print("=" * 60 + "\n")
        
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n\n🛑 Arrêt du serveur...")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Erreur: {e}")
        sys.exit(1)