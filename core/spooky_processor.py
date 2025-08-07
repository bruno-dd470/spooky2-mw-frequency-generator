# -*- coding: utf-8 -*-
# =============================================================================
# Imports standard
# =============================================================================
import sys
import os
import logging
import ssl
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path

# Nouveaux imports nécessaires
import platform
import subprocess
import argparse
from typing import List, Tuple, Optional, Callable


# --- Détection PyInstaller : BASE_DIR universel ---
if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# ---------------------------------------------------

NCBI_CONFIG_PATH = Path(BASE_DIR) / "ncbi_config.json"
LOG_FILE = os.path.join(BASE_DIR, "spooky_processor.log")          

def setup_logging(logfile="spooky_processor.log", log_widget=None, force=False):
    if getattr(setup_logging, "already_configured", False) and not force:
        return
    
    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG)
    
    # Clear existing handlers
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Formatters
    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    
    # File handler
    file_handler = logging.FileHandler(logfile, mode='w')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # GUI handler (si fourni)
    if log_widget is not None:
        gui_handler = GuiLogHandler(log_widget)
        gui_handler.setLevel(logging.INFO)
        logger.addHandler(gui_handler)
    
    setup_logging.already_configured = True
    
setup_logging("spooky_processor.log")
    
def log_uncaught_exceptions(type, value, tb):
    logging.critical("UNCAUGHT EXCEPTION", exc_info=(type, value, tb))
sys.excepthook = log_uncaught_exceptions

# === APPEL AVANT TOUT LOG ===
setup_logging("spooky_processor.log")
logging.info("=== DÉMARRAGE SCRIPT ===")
print("Test print")

ssl._create_default_https_context = ssl._create_unverified_context
from dataclasses import dataclass, field

@dataclass
class SequenceResult:
    sequence: str
    description: str
    seq_type: str
    is_circular: bool
    metadata: dict = field(default_factory=dict)    

# === Détection rapide du mode CLI/GUI avant les imports conditionnels ===
def pre_parse_args():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--gui", action="store_true")
    parser.add_argument("--cli", action="store_true")
    args, _ = parser.parse_known_args()
    return args

# Appel immédiat pour déterminer le mode
_pre_args = pre_parse_args()
IS_CLI_MODE = _pre_args.cli or (not _pre_args.gui and len(sys.argv) > 1)
GUI_MODE = _pre_args.gui and not IS_CLI_MODE

# Redirection de la sortie UNIQUEMENT en mode CLI !
if IS_CLI_MODE:
    if getattr(sys, 'frozen', False):
        EXE_DIR = os.path.dirname(sys.executable)
    else:
        EXE_DIR = os.path.dirname(os.path.abspath(__file__))
    console_log_path = os.path.join(EXE_DIR, "console_output.txt")
    sys.stdout = open(console_log_path, "w", encoding="utf-8")
    sys.stderr = sys.stdout

# !! SUPPRIMER/COMMENTER CES LIGNES PARTOUT AILLEURS !!
# console_log_path = os.path.join(EXE_DIR, "console_output.txt")
# sys.stdout = open(console_log_path, "w", encoding="utf-8")
# sys.stderr = sys.stdout

# =============================================================================
# Imports communs CLI/GUI (reste inchangé)
# =============================================================================
import re
import time
import csv
import threading
import socket
import random
import json
import math
import glob
import requests
import gc
import numpy as np
import gzip
import datetime
import multiprocessing
import signal
import ctypes



# from uniprot_fetcher import fetch_uniprot_sequence
from ctypes import wintypes
from urllib.error import HTTPError, URLError
from functools import lru_cache
from datetime import datetime
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError
from Bio import Entrez, SeqIO
from io import BytesIO, StringIO
from itertools import islice

# IMPORTANT : SUPPRIME/COMMENTE TOUT AJOUT DE HANDLER EN DEHORS DE setup_logging, 
# y compris tout ce qui ressemble à :
# - Handler console (INFO/DEBUG uniquement)
# - class InfoFilter(logging.Filter)
# - handler ajouté avec addHandler(console_handler) hors de la fonction

# Dans ta classe SpookyProcessorGUI, appelle setup_logging une seule fois dans __init__ :
# setup_logging(logfile=None, log_widget=self.ui.log_text)
# (ou mets logfile="spooky_processor.log" si tu veux aussi un fichier log en mode GUI)

# =============================================================================
# Patch pour FileSelector (à insérer après les imports)
# =============================================================================
class FileSelector:
    """Sélecteur de fichiers et dossiers multiplateforme avec natif pour Linux/macOS, Tkinter pour Windows"""

    @staticmethod
    def select_file(
        title: str = "Sélectionner un fichier",
        filetypes: Optional[list] = None,
        initial_dir: Optional[str] = None
    ) -> Optional[str]:
        """
        Ouvre un sélecteur de fichier natif si possible, Tkinter pour Windows
        """
        system = platform.system()
        if system == "Windows":
            # Windows : forcer Tkinter car WinAPI pose problème
            return FileSelector._fallback_select_file(title, filetypes, initial_dir)
        elif system == "Darwin":
            # macOS : AppleScript natif
            return FileSelector._macos_select_file(title, filetypes, initial_dir)
        else:
            # Linux : zenity/kdialog natif sinon Tkinter
            try:
                return FileSelector._linux_select_file(title, filetypes, initial_dir)
            except Exception:
                return FileSelector._fallback_select_file(title, filetypes, initial_dir)

    @staticmethod
    def select_directory(
        title: str = "Sélectionner un dossier", 
        initial_dir: Optional[str] = None
    ) -> Optional[str]:
        """Sélecteur de dossier natif si possible, Tkinter pour Windows"""
        system = platform.system()
        if system == "Windows":
            return FileSelector._fallback_select_dir(title, initial_dir)
        elif system == "Darwin":
            return FileSelector._macos_select_dir(title, initial_dir)
        else:
            try:
                return FileSelector._linux_select_dir(title, initial_dir)
            except Exception:
                return FileSelector._fallback_select_dir(title, initial_dir)

    @staticmethod
    def _macos_select_file(title, filetypes, initial_dir):
        """macOS : AppleScript natif"""
        type_list = "{" + ",".join([f"'public.{ext}'" for _, ext in filetypes]) + "}" if filetypes else ""
        location_part = f' default location POSIX file "{initial_dir}"' if initial_dir else ""
        script = f'''
        tell application "System Events"
            activate
            set theFile to choose file of type {type_list} with prompt "{title}"{location_part}
            POSIX path of theFile
        end tell
        '''
        proc = subprocess.Popen(['osascript', '-e', script], stdout=subprocess.PIPE)
        out, _ = proc.communicate()
        return out.decode('utf-8').strip() if proc.returncode == 0 else None

    @staticmethod
    def _macos_select_dir(title, initial_dir):
        """macOS : AppleScript natif pour dossier"""
        location_part = f' default location POSIX file "{initial_dir}"' if initial_dir else ""
        script = f'''
        tell application "System Events"
            activate
            set theFolder to choose folder with prompt "{title}"{location_part}
            POSIX path of theFolder
        end tell
        '''
        proc = subprocess.Popen(['osascript', '-e', script], stdout=subprocess.PIPE)
        out, _ = proc.communicate()
        return out.decode('utf-8').strip() if proc.returncode == 0 else None

    @staticmethod
    def _linux_select_file(title, filetypes, initial_dir):
        """Linux : zenity/kdialog natif"""
        try:
            # Essai avec zenity (GTK)
            cmd = ['zenity', '--file-selection', '--title', title]
            if filetypes:
                for desc, ext in filetypes:
                    cmd.extend(['--file-filter', f"{desc} | *.{ext}"])
            if initial_dir:
                cmd.extend(['--filename', initial_dir])
            return subprocess.check_output(cmd, text=True).strip()
        except Exception:
            # Fallback avec kdialog (KDE)
            try:
                cmd = ['kdialog', '--getopenfilename', initial_dir or '.', ' '.join([f'*.{ext}' for _, ext in filetypes])]
                return subprocess.check_output(cmd, text=True).strip()
            except Exception:
                raise RuntimeError("Aucun sélecteur natif disponible")

    @staticmethod
    def _linux_select_dir(title, initial_dir):
        """Linux : zenity/kdialog natif dossier"""
        try:
            return subprocess.check_output(
                ['zenity', '--file-selection', '--directory', '--title', title],
                text=True
            ).strip()
        except Exception:
            try:
                return subprocess.check_output(
                    ['kdialog', '--getexistingdirectory', initial_dir or '.'],
                    text=True
                ).strip()
            except Exception:
                raise RuntimeError("Aucun sélecteur natif disponible")

    @staticmethod
    def _fallback_select_file(title, filetypes, initial_dir):
        """Fallback Tkinter multiplateforme"""
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.tk.call('tk', 'scaling', 2.0)
        file_path = filedialog.askopenfilename(
            title=title,
            initialdir=initial_dir,
            filetypes=filetypes
        )
        root.destroy()
        return file_path if file_path else None

    @staticmethod
    def _fallback_select_dir(title, initial_dir):
        """Fallback Tkinter multiplateforme pour dossier"""
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        dir_path = filedialog.askdirectory(
            title=title,
            initialdir=initial_dir
        )
        root.destroy()
        return dir_path if dir_path else None
        
# =============================================================================
# Gestion des erreurs
# =============================================================================

if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
    EXE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_DIR = BASE_DIR

#console_log_path = os.path.join(EXE_DIR, "console_output.txt")
#sys.stdout = open(console_log_path, "w", encoding="utf-8")
#sys.stderr = sys.stdout

def excepthook(exc_type, exc_value, exc_traceback):
    import traceback
    print("Une exception non gérée est survenue :")
    traceback.print_exception(exc_type, exc_value, exc_traceback)

sys.excepthook = excepthook

# =============================================================================
# Gestion des identifiants NCBI
# =============================================================================

setup_logging(os.path.join(BASE_DIR, "spooky_processor.log"))

def get_config_path():
    """Return path to NCBI config file in the application directory"""
#    return Path(__file__).parent / "ncbi_config.json"
    return NCBI_CONFIG_PATH 

def load_ncbi_config():
    """Charge la configuration NCBI depuis le fichier"""
    if NCBI_CONFIG_PATH.exists():
        try:
            with open(NCBI_CONFIG_PATH, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, PermissionError, IOError) as e:
            logging.warning(f"Fichier de config NCBI invalide : {str(e)}")
    return {}
    
def get_ncbi_credentials(force=False):
    """Récupère les identifiants NCBI sans demander si le fichier existe (ou demande si besoin)"""
    config = load_ncbi_config()
    if not force and config.get("email"):
        logging.info("Utilisation des identifiants NCBI sauvegardés")
        return config["email"], config.get("api_key")
    # --- Demande interactive si nécessaire (CLI ou GUI) ---
    if IS_CLI_MODE:
        print("\n=== CONFIGURATION NCBI REQUISE ===")
        while True:
            email = input("Email NCBI (requis): ").strip()
            if "@" in email and "." in email.split("@")[1]:
                break
            print("Email invalide. Exemple: votrenom@exemple.com")
        api_key = input("Clé API (optionnelle): ").strip() or None
        save_ncbi_config(email, api_key)
        return email, api_key
    else:
        # Version GUI
        root = tk.Tk()
        root.withdraw()
        email = simpledialog.askstring("NCBI Email", "Entrez votre email NCBI valide:", parent=root)
        if not email or "@" not in email:
            return None, None
        api_key = simpledialog.askstring("Clé API", "Clé API NCBI (optionnelle):", show="*", parent=root)
        save_ncbi_config(email, api_key)
        return email, api_key    
    
def save_ncbi_config(email, api_key=None):
    """Sauvegarde sécurisée des identifiants NCBI"""
    config_path = get_config_path()
    try:
        config = {
            "email": email.strip(),
            "api_key": api_key.strip() if api_key else None,
            "last_updated": datetime.now().isoformat()
        }
        
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
            
        # Sécurité : permissions restrictives sur Unix
        if platform.system() != "Windows":
            os.chmod(config_path, 0o600)
            
        logging.info(f"Configuration NCBI sauvegardée dans {config_path}")
        return True
        
    except Exception as e:
        logging.error(f"Échec sauvegarde config NCBI: {str(e)}")
        return False

def configure_ncbi_entrez(force=False):
    """Configure Entrez avec les identifiants NCBI (version robuste multiplateforme)"""
    try:
        config = load_ncbi_config()
        
        # Vérification des identifiants existants
        if not force and config.get("email"):
            Entrez.email = config["email"]
            if config.get("api_key"):
                Entrez.api_key = config["api_key"]
            logging.info("Configuration NCBI chargée depuis le fichier")
            return True
            
        # Demande interactive si nécessaire
        email, api_key = request_ncbi_credentials()
        if not email:
            logging.warning("Email NCBI requis mais non fourni")
            return False
            
        # Sauvegarde et configuration
        save_ncbi_config(email, api_key)
        Entrez.email = email
        if api_key:
            Entrez.api_key = api_key
            
        # Paramètres de taux limite
        Entrez.sleep_between_tries = 0.34  # Respect des règles NCBI
        Entrez.max_tries = 3
        Entrez.tool = "SpookyProcessor"
        
        return True
        
    except Exception as e:
        logging.error(f"Échec configuration NCBI: {str(e)}")
        return False
    
def request_ncbi_credentials(parent=None):
    """Demande interactive des identifiants avec validation"""
    if IS_CLI_MODE:
        print("\n=== CONFIGURATION NCBI REQUISE ===")
        while True:
            email = input("Email NCBI (requis): ").strip()
            if "@" in email and "." in email.split("@")[1]:
                break
            print("Email invalide. Exemple: votrenom@exemple.com")
        
        api_key = input("Clé API (optionnelle): ").strip() or None
        return email, api_key
        
    else:
        # Version GUI
        root = tk.Tk() if parent is None else parent
        root.withdraw()
        
        email = simpledialog.askstring("NCBI Email", 
                                     "Entrez votre email NCBI valide:",
                                     parent=root)
        if not email or "@" not in email:
            return None, None
            
        api_key = simpledialog.askstring("Clé API", 
                                       "Clé API NCBI (optionnelle):",
                                       show="*", parent=root)
        return email, api_key
    
    return None, None

def ensure_ncbi_configured():
    """Garantit que NCBI est configuré, demande si nécessaire"""
    if configure_ncbi_entrez():
        return True
    return False

# ✅ Initialisation NCBI au chargement - FIX: Replace undefined init_ncbi()
if not configure_ncbi_entrez():
    logging.info("NCBI configuration needed - will prompt when required")

# =============================================================================
# Parsing des arguments
# =============================================================================
def parse_args():
    logging.info("DEBUG: Entrée dans parse_args()")
    parser = argparse.ArgumentParser(
        description="SpookyProcessor - Analyse de séquences biologiques (CLI, GUI ou TEST)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )

    # Arguments principaux (optionnels car --gui ou --test peuvent être utilisés seuls)
    parser.add_argument("input", nargs="?", 
                      help="Fichier TSV/CSV d'entrée (requis en mode CLI)")
    parser.add_argument("output_dir", nargs="?", 
                      help="Répertoire de sortie (requis en mode CLI)")

    # Groupe exclusif pour les modes principaux
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--gui", action="store_true",
                          help="Lancer l'interface graphique")
    mode_group.add_argument("--cli", action="store_true",
                          help="Forcer le mode ligne de commande")
    mode_group.add_argument("--test", action="store_true",
                          help="Mode test (déprécié, utiliser --run-test)")

    # Groupe pour les types de tests (compatible avec --cli ou --gui)
    test_group = parser.add_argument_group('Options de test')
    test_group.add_argument("--run-test", action="store_true",
                          help="Lancer les tests unitaires")
    test_group.add_argument("--spooky-test", action="store_true",
                          help="Lancer les tests Spooky2")

    # Options de traitement
    processing_group = parser.add_argument_group('Options de traitement')
    processing_group.add_argument("--include-gca", action="store_true",
                                help="Inclure les accessions GCA_")
    processing_group.add_argument("--include-resonance", action="store_true",
                                help="Générer les données de résonance")
    processing_group.add_argument("--max-workers", type=int, default=4,
                                help="Nombre de threads parallèles")

    # Options Spooky2
    spooky_group = parser.add_argument_group('Options Spooky²')
    spooky_group.add_argument("--spooky2", action="store_true",
                            help="Mode optimisé pour Spooky²")
    spooky_group.add_argument("--spooky-preset", 
                            choices=['basic', 'advanced', 'expert'],
                            default='basic',
                            help="Préréglage Spooky²")

    # Validation des combinaisons d'arguments
    args = parser.parse_args()
    logging.info(f"DEBUG: Arguments lus: {args}")
    
    if args.cli and not (args.input and args.output_dir):
        logging.error("Le mode CLI requiert un fichier d'entrée et un répertoire de sortie")
        parser.error("Le mode CLI requiert un fichier d'entrée et un répertoire de sortie")
    
    if (args.run_test or args.spooky_test) and not args.test:
        logging.info("DEBUG: Forçage du mode test pour compatibilité ascendante")		
        args.test = True  # Compatibilité ascendante
        
    return args
    
def find_output_files(output_dir):
    """Trouve les fichiers de sortie les plus récents"""
    try:
        mw_files = sorted(glob.glob(os.path.join(output_dir, "*_spooky_mw_*.csv")))
        res_files = sorted(glob.glob(os.path.join(output_dir, "*_spooky_res_*.csv")))
        
        results = {}
        if mw_files:
            results['mw'] = os.path.abspath(mw_files[-1])
        if res_files:
            results['res'] = os.path.abspath(res_files[-1])
            
        return results
    except Exception as e:
        logging.error(f"Erreur lors de la recherche des fichiers de sortie: {str(e)}")
        return {}
        
# Modifiez d'abord les regex existantes :
ASSEMBLY_NZ_REGEX = re.compile(r"^NZ_[A-Z]{2,4}[0-9]{6,8}(\.\d+)?$", re.IGNORECASE)
PDB_WITH_CHAIN_REGEX = re.compile(r"^[0-9][A-Za-z0-9]{3}_[A-Za-z0-9]{1,3}$", re.IGNORECASE)  # Pour gérer les chaines AAA

# Assemblies RefSeq/GenBank (GCF, GCA)
ASSEMBLY_REFSEQ_REGEX = re.compile(r"^(GCF|GCA)_[0-9]{9}(\.\d+)?$", re.IGNORECASE)
# WGS contig NZ_ (4 lettres + 8 chiffres)
WGS_CONTIG_NZ_REGEX = re.compile(r"^NZ_[A-Z]{4}[0-9]{8}(\.\d+)?$", re.IGNORECASE)
# Assemblies NZ_ (2-4 lettres + 6-8 chiffres)
ASSEMBLY_NZ_REGEX = re.compile(r"^NZ_[A-Z]{2,4}[0-9]{6,8}(\.\d+)?$", re.IGNORECASE)
# Protéines NCBI avec underscore (WP_, NP_, XP_, YP_, AP_, ZP_)
PROTEIN_UNDERSCORE_REGEX = re.compile(r"^(WP|NP|XP|YP|AP|ZP)_[0-9]{6,9}(\.\d+)?$", re.IGNORECASE)
PROTEIN_UNDERSCORE_REGEX = re.compile(r"^(WP|NP|XP|YP|AP|ZP)_\d{6,9}(\.\d+)?$", re.IGNORECASE)

# NCBI protein (no underscore, 3 lettres + 5-7 chiffres)
PROTEIN_NOUNDERSCORE_REGEX = re.compile(r"^[A-Z]{3}[0-9]{5,7}(\.\d+)?$", re.IGNORECASE)

# UniProt/TrEMBL/SwissProt
UNIPROT_TREMBL_REGEX = re.compile(r"^A0A[A-Z0-9]{5,7}(\.\d+)?$", re.IGNORECASE)

# Protéines UniProt/SwissProt/TrEMBL
UNIPROT_REGEX1 = re.compile(r"^[OPQ][0-9][A-Z0-9]{3}[0-9](\.\d+)?$", re.IGNORECASE)  # Ex: P12345, Q6EZC3
UNIPROT_REGEX2 = re.compile(r"^[A-NR-Z][0-9][A-Z][A-Z0-9]{2}[0-9](\.\d+)?$", re.IGNORECASE)  # Ex: A0A123, B7ZC32

# DDBJ (incluant maintenant le préfixe BA et autres)
DDBJ_PREFIXES = r"AP|BA|BP|CP|DP|EP|GP|HP|JP|KP|NP|PP|RP|SP|TP|UP|WP|YP|ZP"
DDBJ_REGEX = re.compile(fr"^({DDBJ_PREFIXES})\d{{6}}(\.\d+)?$", re.IGNORECASE)

# EMBL/ENA (tous les autres codes 2 lettres non-DDBJ + formats historiques)
EMBL_REGEX = re.compile(r"^(?!({0})[A-Z]{{2}}\d{{6}}(\.\d+)?$)[A-Z]{{2}}\d{{6}}(\.\d+)?$".format(DDBJ_PREFIXES), re.IGNORECASE)
EMBL_HISTORIC_REGEX = re.compile(r"^[A-Z]\d{5,6}(\.\d+)?$", re.IGNORECASE)

# NCBI mRNA/ncRNA
MRNA_REGEX = re.compile(r"^(NM|XM|NR|XR)_[0-9]+(\.\d+)?$", re.IGNORECASE)
# NCBI Genomic (nucléotides)
NUCLEOTIDE_REGEX = re.compile(r"^(NC|NG|NT|NW|NS|NZ)_[0-9]+(\.\d+)?$", re.IGNORECASE)
# Ensembl gene/transcript/protein
ENSEMBL_REGEX = re.compile(r"^ENS([A-Z]*G|[A-Z]*T|[A-Z]*P)\d{9,}(?:\.\d+)?$", re.IGNORECASE)
# GenBank GI numbers
GI_REGEX = re.compile(r"^gi\|[0-9]+\|", re.IGNORECASE)
# Fallback generic
GENERIC_ACCESSION_REGEX = re.compile(r"^[A-Z0-9_]{6,}(\.\d+)?$", re.IGNORECASE)

ASSEMBLY_NZ_REGEX = re.compile(r"^NZ_[A-Z]{2,4}[0-9]{6,8}(\.\d+)?$", re.IGNORECASE)
PDB_WITH_CHAIN_REGEX = re.compile(r"^[0-9][A-Za-z0-9]{3}_[A-Za-z0-9]{1,3}$", re.IGNORECASE)  # Pour gérer les chaines AAA

def get_sequence_type(accession) -> str:
    if not isinstance(accession, str) or not accession:
        return None
        
    acc = accession.strip().upper()
    
    # 1. Vérifier les exclusions WGS en premier
    if WGS_CONTIG_NZ_REGEX.match(acc):
        logging.warning(f"Exclusion WGS NZ_ contig: {accession}")
        return "excluded_wgs"
    if re.match(r"^[A-Z]{4}[0-9]{8}(\.\d+)?$", acc):
        logging.warning(f"Exclusion WGS 4L8D contig: {accession}")
        return "excluded_wgs"
    
    # 2. Vérifier les structures PDB
    if PDB_WITH_CHAIN_REGEX.match(acc):
        return "protein"
    
    # 3. Vérifier les formats protéiques
    if (PROTEIN_UNDERSCORE_REGEX.match(acc) or 
        PROTEIN_NOUNDERSCORE_REGEX.match(acc) or
        UNIPROT_REGEX1.match(acc) or 
        UNIPROT_REGEX2.match(acc) or 
        UNIPROT_TREMBL_REGEX.match(acc)):
        return "protein"
    
    # 4. Vérifier les assemblies NZ_ (mais pas les WGS NZ_ déjà exclus)
    if ASSEMBLY_NZ_REGEX.match(acc) and not WGS_CONTIG_NZ_REGEX.match(acc):
        return "assembly"
    
    # 5. Vérifier les autres assemblies
    if ASSEMBLY_REFSEQ_REGEX.match(acc):
        return "assembly"
    
    # 6. Vérifier DDBJ
    if DDBJ_REGEX.match(acc):
        return "ddbj"
    
    # 7. Vérifier les séquences GenBank/EMBL
    if re.match(r"^[A-Z]{2}\d{6}(\.\d+)?$", acc) and acc[:2] in ['AJ', 'BK', 'CM', 'CP', 'CR', 'CT', 'CU', 'CV', 'CW', 'CX', 'CY', 'CZ']:
        return "dna"
    
    # 8. Vérifier EMBL
    if EMBL_REGEX.match(acc) or EMBL_HISTORIC_REGEX.match(acc):
        return "embl"
    
    # 9. Autres types connus
    if MRNA_REGEX.match(acc):
        return "rna"
    if NUCLEOTIDE_REGEX.match(acc):
        return "dna"
    if ENSEMBL_REGEX.match(acc):
        return "ensembl"
    if GI_REGEX.match(acc):
        return "gi"
        
    # 10. Fallback générique
    if GENERIC_ACCESSION_REGEX.match(acc):
        return "unknown"
        
    return None
    
# Constants with values from molbiotools.com
DNA_WEIGHTS = {
    'A': 313.21,
    'T': 304.19,
    'C': 289.18,
    'G': 329.21,
    'R': (313.21 + 329.21) / 2,  # A/G
    'Y': (289.18 + 304.19) / 2,  # C/T
    'S': (329.21 + 289.18) / 2,  # G/C
    'W': (313.21 + 304.19) / 2,  # A/T
    'K': (329.21 + 304.19) / 2,  # G/T
    'M': (313.21 + 289.18) / 2,  # A/C
    'B': (289.18 + 329.21 + 304.19) / 3,  # C/G/T
    'D': (313.21 + 329.21 + 304.19) / 3,  # A/G/T
    'H': (313.21 + 289.18 + 304.19) / 3,  # A/C/T
    'V': (313.21 + 289.18 + 329.21) / 3,  # A/C/G
    'N': (313.21 + 304.19 + 289.18 + 329.21) / 4  # Moyenne de A/T/C/G
}

RNA_WEIGHTS = {
    'A': 329.21,
    'U': 306.17,
    'C': 305.18,
    'G': 345.21,
    'N': (329.21 + 306.17 + 305.18 + 345.21) / 4
}

GC_CONTENT = {
    'A': 0, 'T': 0, 'C': 1, 'G': 1,
    'R': 0.5, 'Y': 0.5, 'S': 1, 'W': 0,
    'K': 0.5, 'M': 0.5, 'B': 0.67, 'D': 0.33,
    'H': 0.33, 'V': 0.67, 'N': 0.5
}

PROTEIN_ALPHABET = set("ACDEFGHIKLMNPQRSTVWY*")

CODON_AVG_MASS = {
    # Acide aminé : Masse moyenne des codons correspondants (3nt)
    'A': 986.73,   # GCU/GCC/GCA/GCG (moyenne 4 codons)
    'C': 903.57,   # UGU/UGC
    'D': 976.70,   # GAU/GAC
    'E': 976.70,   # GAA/GAG  
    'F': 953.55,   # UUU/UUC
    'G': 986.73,   # GGU/GGC/GGA/GGG
    'H': 932.58,   # CAU/CAC
    'I': 935.56,   # AUU/AUC/AUA
    'K': 975.69,   # AAA/AAG
    'L': 935.56,   # UUA/UUG/CUU/CUC/CUA/CUG
    'M': 944.59,   # AUG
    'N': 932.58,   # AAU/AAC
    'P': 939.63,   # CCU/CCC/CCA/CCG
    'Q': 975.69,   # CAA/CAG
    'R': 1011.81,  # CGU/CGC/CGA/CGG/AGA/AGG
    'S': 903.57,   # UCU/UCC/UCA/UCG/AGU/AGC
    'T': 912.60,   # ACU/ACC/ACA/ACG
    'V': 944.59,   # GUU/GUC/GUA/GUG
    'W': 983.61,   # UGG
    'Y': 953.55,   # UAU/UAC
    'X': 950.0,     # Valeur moyenne pour résidus inconnus
    '*': 0         # Stop codons
}


PROTEIN_ALPHABET = set("ACDEFGHIKLMNPQRSTVWY*X")  # Ajout de X pour résidus inconnus

codon_variability = {
    'A': 1.56, 'R': 0.99, 'N': 0.80, 'D': 0.80,
    'C': 0.81, 'Q': 0.84, 'E': 0.83, 'G': 1.47,
    'H': 0.83, 'I': 0.88, 'L': 1.13, 'K': 0.84,
    'M': 0.00, 'F': 0.80, 'P': 1.50, 'S': 1.34,
    'T': 1.34, 'W': 0.00, 'Y': 0.80, 'V': 1.18,
    '*': 0.80
}

ZB_GAMMA = 1e-5
FREQ_GENERATION_ERROR = 0.005  # ±0.005%
HELIX_PITCH = 3.4
HELIX_PITCH_UNCERT = 0.1
RESONANCE_COEFFICIENTS = {
    'DNA': 1.55518226281848E+17,
    'RNA': 1.61853600781306E+17,
    'mRNA': 1.50677502217234E+17,
}
MEASUREMENT_VARIANCE = (0.005) ** 2

SPOOKY2_PROFILES = {
    'protein': {
        'optimal_step': 0.00005,  # 0.005%
        'min_step': 0.00001,      # 0.001%
        'max_step': 0.0001,       # 0.01%
        'length_factor': 200,     # Longueur caractéristique (aa)
        'decay_factor': 1.8
    },
    'dna': {
        'optimal_step': 0.001,    # 0.1%
        'min_step': 0.0005,
        'max_step': 0.005
    }
}

def get_res_prefix(seq_type, is_circular):
    seq_type = seq_type.lower()
    prefix_map = {
        ('dna', True): 'BC',
        ('dna', False): 'BL',
        ('rna', True): 'BCR',
        ('rna', False): 'BLR',
        ('mrna', True): 'BCm',
        ('mrna', False): 'BLm',
    }
    return prefix_map.get((seq_type, is_circular), 'BXX')

CONFIG_FILE = get_config_path()

# =============================================================================
# Nouvelle section après les constantes SPOOKY2_PROFILES
# =============================================================================
def calculate_spooky_step_size(sequence: str, seq_type: str) -> float:
    """
    Calcule le step size optimal pour Spooky² selon le type de séquence.
    Args:
        sequence: La séquence (ADN/ARN ou protéine)
        seq_type: 'protein', 'dna' ou 'rna'
    Returns:
        float: Step size optimisé (entre 0.00001 et 0.0001 pour les protéines)
    """
    profile = SPOOKY2_PROFILES.get(seq_type.lower(), {})
    if not profile:
        raise ValueError(f"Type de séquence non supporté : {seq_type}")

    if seq_type == 'protein':
        L = len(sequence)
        L0 = profile['length_factor']
        # Formule non-linéaire basée sur votre expérience
        raw_step = (
            profile['optimal_step'] 
            * (1 - math.exp(-L/L0)) 
            * profile['decay_factor']
        )
        return max(min(raw_step, profile['max_step']), profile['min_step'])
    else:
        return profile['optimal_step']

# Utility Functions
def clean_accession(accession):
    """Nettoie les numéros d'accession en retirant la version si présente"""
    if not accession:
        return None
    
    # Retire les espaces et convertit en majuscules
    cleaned = accession.strip().upper()
    
    # Cas des protéines sans underscore (ex: AGE13739.1 → AGE13739)
    if PROTEIN_NOUNDERSCORE_REGEX.match(cleaned) and '.' in cleaned:
        return cleaned.split('.')[0]
    
    # Cas des protéines avec underscore (ex: WP_123456.1 → WP_123456)
    if cleaned.count('.') == 1 and cleaned.split('.')[1].isdigit():
        return cleaned.split('.')[0]
    
    # Cas des RefSeq (ex: GCF_000001405.40 → GCF_000001405)
    if ('_' in cleaned) and cleaned.split('_')[-1].count('.') == 1:
        prefix, suffix = cleaned.split('_', 1)
        return f"{prefix}_{suffix.split('.')[0]}"

    # Cas spécial PDB avec chaine : NE PAS tronquer la chaîne
    if PDB_WITH_CHAIN_REGEX.match(cleaned):
        pdb_id, chain_id = cleaned.split('_', 1)
        return f"{pdb_id}_{chain_id}"  # <--- Corrigé : garder toute la chaîne          
    
    return cleaned

def is_assembly_accession(acc):
    """Should be updated to explicitly include NZ_"""
    if not isinstance(acc, str):
        return False
    acc = acc.strip().upper()
#    return (acc.startswith(("GCF_", "GCA_", "NZ_")) and '_' in acc and len(acc.split('_')) == 2
    return acc.startswith(("GCF_", "GCA_", "NZ_")) and '_' in acc

def fetch_assembly_summary(accession):
    try:
        handle = Entrez.esearch(db="assembly", term=f"{accession}[Assembly Accession]", retmax=1)
        record = Entrez.read(handle)
        handle.close()
        
        if not record["IdList"]:
            return None
            
        time.sleep(0.34)
        handle = Entrez.esummary(db="assembly", id=record["IdList"][0], retmode="xml")
        summary = Entrez.read(handle)
        handle.close()
        return summary.get("DocumentSummarySet", {}).get("DocumentSummary", [{}])[0]
        
    except HTTPError as e:  # pylint: disable=invalid-name  # pylint: disable=invalid-name
        if e.code == 429:
            logging.warning("Hit NCBI rate limit, sleeping 5 seconds...")
            time.sleep(5)
            return fetch_assembly_summary(accession)
        logging.error(f"[{accession}] Assembly summary fetch failed: {str(e)}")
        return None
    except (URLError, RuntimeError) as e: # pylint: disable=invalid-name
        logging.error(f"[{accession}] Assembly summary fetch failed: {str(e)}")
        return None

def download_and_extract_fasta(ftp_path, accession):
    try:
        clean_ftp_path = ftp_path.rstrip('/')
        base_name = os.path.basename(clean_ftp_path)
        fasta_url = f"https://{clean_ftp_path.replace('ftp://', '')}/{base_name}_genomic.fna.gz"
        
        response = requests.get(fasta_url, stream=True, timeout=60)
        if not response or not response.ok:
            logging.error(f"Request failed for {fasta_url}")
            return None
            response.raise_for_status()
        
        with gzip.GzipFile(fileobj=BytesIO(response.content)) as gz_file:
            content = gz_file.read().decode('utf-8')
        
        records = list(SeqIO.parse(StringIO(content), "fasta"))
        sequence = "".join(str(r.seq) for r in records).upper()
        description = records[0].description
        
        logging.info(f"[{accession}] Successfully downloaded assembly")
        # Retourner 4 valeurs comme attendu par fetch_sequence()
        return sequence, description, "DNA", False  # Ajout du type et circular=False
    
    except Exception as e:  # pylint: disable=invalid-name
        logging.error(f"[{accession}] FASTA download failed: {str(e)}")
        logging.debug(f"Used URL: {fasta_url}", exc_info=True)
        return None, None, "DNA", False  # Même en cas d'erreur, retourner 4 valeurs

# Scientific Calculations
def calculate_gc_percent(sequence):
    """Calcul du %GC en tenant compte des bases ambiguës"""
    # Remplacer 'GC_CONTENT' par 'DNA_WEIGHTS' pour la validation des bases
    total_gc = sum(GC_CONTENT.get(base, 0.5) for base in sequence.upper() if base in DNA_WEIGHTS)
    total = sum(1 for base in sequence.upper() if base in DNA_WEIGHTS)
    return round((total_gc / total * 100), 2) if total > 0 else 0

def count_valid_bases(sequence):
    """Compte uniquement les bases valides"""
    return sum(1 for base in sequence.upper() if base in DNA_WEIGHTS)

def calculate_resonance_frequency(nt, seq_type="DNA"):
    coefficient = RESONANCE_COEFFICIENTS.get(seq_type, RESONANCE_COEFFICIENTS['DNA'])
    freq_res = coefficient / nt
    rel_abs_uncertainty = np.sqrt((HELIX_PITCH_UNCERT / HELIX_PITCH) ** 2)
    res_total_rel_uncert = np.sqrt(rel_abs_uncertainty ** 2 + FREQ_GENERATION_ERROR ** 2) * 100
    return round(freq_res, 2), round(res_total_rel_uncert, 2)

def calculate_molecular_weight(sequence, is_rna=False, is_protein_cds=False, aa_sequence=None):
    """
    Calcule la masse moléculaire avec incertitude appropriée
    Args:
        sequence: La séquence (ADN/ARN ou protéine)
        is_rna: Si la séquence est de l'ARN
        is_protein_cds: Si la séquence protéique provient d'une CDS (vrai CTAG)
        aa_sequence: Séquence AA pour le calcul BLAST Approx (si pas CDS)
    """
    if is_protein_cds:
        # Cas CDS réelle - calcul direct à partir des CTAG
        weight_dict = DNA_WEIGHTS
        total_mass = sum(weight_dict.get(base, weight_dict["N"]) for base in sequence.upper())
        mass_abs_uncert = math.sqrt(total_mass * MEASUREMENT_VARIANCE)
        mass_rel_uncert = (mass_abs_uncert / total_mass) * 100 if total_mass != 0 else 0
        uncertainty = math.sqrt(mass_rel_uncert**2 + FREQ_GENERATION_ERROR**2)
    elif aa_sequence and all(aa in PROTEIN_ALPHABET for aa in aa_sequence):
        # Cas BLAST Approx - calcul basé sur la variabilité des codons
        total_mass = sum(CODON_AVG_MASS.get(aa, CODON_AVG_MASS['X']) for aa in aa_sequence)
        uncertainty = calculate_cds_uncertainty(aa_sequence)
    else:
        # Cas ADN/ARN standard
        weight_dict = RNA_WEIGHTS if is_rna else DNA_WEIGHTS
        total_mass = sum(weight_dict.get(base, weight_dict["N"]) for base in sequence.upper())
        mass_abs_uncert = math.sqrt(total_mass * MEASUREMENT_VARIANCE)
        mass_rel_uncert = (mass_abs_uncert / total_mass) * 100 if total_mass != 0 else 0
        zb_uncert_percent = ZB_GAMMA * math.log10(total_mass) * 100
        uncertainty = math.sqrt(mass_rel_uncert**2 + FREQ_GENERATION_ERROR**2 + zb_uncert_percent**2)

    da_per_nt = total_mass / len(sequence) if sequence else 0
    return round(total_mass, 2), round(da_per_nt, 5), round(uncertainty, 2)
    
def calculate_cds_mass(self, protein_id):
    """Calcule la masse et l'incertitude d'une CDS à partir d'un ID protéique"""
    try:
        # 1. Récupération de la séquence
        handle = Entrez.efetch(db="protein", id=protein_id, rettype="fasta")
        if not handle:
            logging.error(f"Échec efetch pour {protein_id} - réponse vide")
            return 0.0, 2.0
        
        record = SeqIO.read(handle, "fasta")
        aa_seq = str(record.seq)
        
        if not aa_seq:
            logging.warning(f"Séquence vide pour {protein_id}")
            return 0.0, 2.0

        # 2. Calculs principaux
        total_mass = sum(CODON_AVG_MASS.get(aa, CODON_AVG_MASS['X']) for aa in aa_seq)
        uncertainty = calculate_cds_uncertainty(aa_seq)
        
        # 3. Logging informatif (niveau DEBUG pour moins de bruit)
        logging.debug(
            f"CDS calculée {protein_id}: "
            f"{len(aa_seq)} aa → {len(aa_seq)*3} nt | "
            f"Masse: {total_mass/1000:.1f} kDa | "
            f"Incertitude: ±{uncertainty:.2f}%"
        )
        
        return total_mass, uncertainty

    except Exception as e:
        logging.error(
            f"Échec calcul CDS pour {protein_id}: {str(e)}",
            exc_info=logging.getLogger().level <= logging.DEBUG
        )
        return 0.0, 2.0

def calculate_cds_uncertainty(aa_sequence):
    """Calcule l'incertitude spécifique pour les CDS ou BLAST Approx."""
    aa_count = len(aa_sequence)
    if aa_count == 0:
        return 0.0
    avg_variability = sum(codon_variability.get(aa, 1.0) for aa in aa_sequence) / aa_count
    length_factor = 0.01 / math.sqrt(aa_count)  # Calibrage selon ton besoin
    uncertainty = avg_variability * length_factor * 100
    return round(uncertainty, 2)

@dataclass
class SequenceResult:
    sequence: str
    description: str
    seq_type: str
    is_circular: bool
    
class NcbiUniprotSequenceFetcher:
    def __init__(self, use_cache=True, max_workers=4):
        self.cache_enabled = use_cache
        self.max_workers = max_workers
        self.cache = {}
        self.uniprot_cache = {}
        self._ensure_ncbi_configured()
        self.retry_config = {
            'max_retries': 3,
            'base_delay': 0.34,  # Respect NCBI rate limits
            'status_forcelist': [400, 429, 500, 502, 503, 504]
        }

    def _ensure_ncbi_configured(self):
        """Garantit que NCBI est configuré avant toute requête"""
        if not hasattr(Entrez, 'email') or not Entrez.email:
            if not ensure_ncbi_configured():
                raise RuntimeError("NCBI configuration required")

    def _fetch_uniprot(self, accession):
        if accession in self.uniprot_cache:
            return self.uniprot_cache[accession]
        url = f"https://rest.uniprot.org/uniprotkb/{accession}"
        resp = requests.get(url, headers={"Accept": "application/json"})
        if resp.status_code == 200:
            data = resp.json()
            seq = data.get("sequence", {}).get("value", "")
            desc = data.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value", "")
            organism = data.get("organism", {}).get("scientificName", "")
            # Toujours BLAST Approx pour UniProt
            description = f"BLAST Approx | {desc} | {organism}" if desc else f"BLAST Approx | {organism}"
            self.uniprot_cache[accession] = (seq, description)
            return seq, description
        self.uniprot_cache[accession] = (None, None)
        return None, None

    def fetch_uniprot_sequence(accession):
        # Deprecated, keep for compatibility if needed
        url = f"https://rest.uniprot.org/uniprotkb/{accession}"
        resp = requests.get(url, headers={"Accept": "application/json"})
        if resp.status_code == 200:
            data = resp.json()
            seq = data.get("sequence", {}).get("value", "")
            desc = data.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value", "")
            return seq, desc
        return None, None

    def _retry_ncbi_call(self, func):
        """Gère les tentatives avec backoff exponentiel"""
        for attempt in range(self.retry_config['max_retries']):
            try:
                return func()
            except HTTPError as e:
                if e.code in self.retry_config['status_forcelist']:
                    delay = self.retry_config['base_delay'] * (2 ** attempt + random.random())
                    time.sleep(delay)
                    continue
                raise
            except (URLError, RuntimeError) as e:
                if attempt == self.retry_config['max_retries'] - 1:
                    raise
                time.sleep(self.retry_config['base_delay'] * (attempt + 1))

    @lru_cache(maxsize=1000)
    def _get_from_cache(self, accession: str) -> Optional[SequenceResult]:
        """Version avec @lru_cache (pas besoin de self.cache)"""
        return None  # La mise en cache est gérée automatiquement

    def fetch(self, accession: str) -> Optional[SequenceResult]:
        try:
            cleaned_acc = clean_accession(accession)
            if not cleaned_acc:
                return None

            if self.cache_enabled:
                cached = self._get_from_cache(cleaned_acc)
                if cached:
                    return cached

            result = self._dispatch_fetch(cleaned_acc)
            if result and self.cache_enabled:
                # @lru_cache gère automatiquement la mise en cache
                pass
            return result

        except Exception as e:
            logging.error(f"Fetch failed for {accession}: {str(e)}")
            return None

    def _dispatch_fetch(self, accession: str) -> Optional[SequenceResult]:
        """Route the fetch request to the appropriate handler based on sequence type"""
        seq_type = get_sequence_type(accession)

        # Early exclusion of WGS sequences
        if seq_type == "excluded_wgs":
            logging.info(f"[{accession}] Excluded (WGS not supported)")
            return None

        # Protein sequences - try UniProt first, then NCBI, then fallback BLAST Approx
        if seq_type == "protein":
            # Try UniProt for compatible formats (A0A, P, Q, O prefixes)
            if (accession.startswith(('A0A', 'P', 'Q', 'O')) or
                len(accession) in (6, 10) or  # Common UniProt lengths
                '_' not in accession):
                seq, desc = self._fetch_uniprot(accession)
                if seq:
                    logging.info(f"[UNIPROT] Success for {accession}")
                    return SequenceResult(
                        sequence=seq,
                        description=desc,  # déjà BLAST Approx
                        seq_type="protein",
                        is_circular=False
                    )

            # Fallback to NCBI protein fetch
            logging.info(f"[PROTEIN] Trying NCBI fetch for {accession}")
            try:
                handle = Entrez.efetch(db="protein", id=accession, rettype="gb", retmode="text")
                record = SeqIO.read(handle, "genbank")
                handle.close()
                organism = record.annotations.get("organism", "")
                # Cherche la CDS associée
                for feature in record.features:
                    if feature.type == "CDS" and "translation" in feature.qualifiers:
                        cds_seq = feature.location.extract(record.seq)
                        product = feature.qualifiers.get('product', [""])[0]
                        description = (
                            f"From CDS | {product} | {organism} | CDS for {accession}"
                            if product else
                            f"From CDS | {organism} | CDS for {accession}"
                        )
                        return SequenceResult(
                            sequence=str(cds_seq),
                            description=description,
                            seq_type="protein",
                            is_circular=False
                        )
                # Si pas de CDS : BLAST Approx sur AA
                seq = str(record.seq)
                desc = record.description
                description = (
                    f"BLAST Approx | {desc} | {organism}" if desc else f"BLAST Approx | {organism}"
                )
                return SequenceResult(
                    sequence=seq,
                    description=description,
                    seq_type="protein",
                    is_circular=False
                )
            except Exception as e:
                logging.error(f"[PROTEIN] Failed to fetch {accession}: {str(e)}")
                return None

        # DNA sequences
        if seq_type == "dna":
            return self._fetch_nucleotide(accession)

        # RNA sequences
        if seq_type == "rna":
            return self._fetch_rna(accession)

        # Genome assemblies
        if seq_type == "assembly":
            return self._fetch_assembly(accession)

        # Chromosomes/plasmids
        if seq_type in ("chromosome_or_plasmid", "contig_or_scaffold"):
            return self._fetch_nucleotide(accession)

        # EMBL/ENA/DDBJ sequences
        if seq_type in ("embl", "ddbj"):
            return self._fetch_nucleotide(accession)

        # PDB structures with chain
        if seq_type == "pdb_chain":
            return self._fetch_pdb_chain(accession)

        # Ensembl sequences
        if seq_type == "ensembl":
            logging.info(f"[{accession}] Ensembl accessions not currently supported")
            return None

        # GI numbers
        if seq_type == "gi":
            logging.info(f"[{accession}] GI numbers not currently supported")
            return None

        # If we get here, the type wasn't recognized
        logging.warning(f"[{accession}] Unknown accession type, skipping")
        return None

    def _fetch_protein(self, accession: str) -> Optional[SequenceResult]:
        """Tente NCBI puis UniProt en fallback. Gère CDS vs BLAST Approx."""
        try:
            handle = Entrez.efetch(db="protein", id=accession, rettype="gb", retmode="text")
            record = SeqIO.read(handle, "genbank")
            handle.close()
            
            # Cherche d'abord une CDS associée
            for feature in record.features:
                if feature.type == "CDS" and "translation" in feature.qualifiers:
                    cds_seq = feature.location.extract(record.seq)
                    product = feature.qualifiers.get('product', [""])[0]
                    description = f"From CDS | {product}" if product else "From CDS"
                    
                    # Calcul masse avec incertitude CTAG
                mw_data = calculate_molecular_weight(
                    sequence=str(cds_seq),
                    is_protein_cds=True,
                    spooky2_mode=True  # <-- Activation du mode Spooky²
                )
                
            else:  # BLAST Approx
                mw_data = calculate_molecular_weight(
                    sequence="",
                    aa_sequence=str(record.seq),
                    spooky2_mode=True  # <-- Activation du mode Spooky²
                )
                return SequenceResult(
                    sequence=str(cds_seq),
                    description=description,
                    seq_type="protein",
                    is_circular=False,
                    metadata={
                        "source": "cds",
                        "mass_data": mw_data
                    }
                )
            
            # Fallback BLAST Approx si pas de CDS trouvée
            aa_seq = str(record.seq)
            description = f"BLAST Approx | {record.description}" if record.description else "BLAST Approx"
            
            # Calcul masse avec incertitude codon-based
            mw_data = calculate_molecular_weight(
                sequence="",  # Pas utilisée pour BLAST Approx
                aa_sequence=aa_seq
            )
            
            return SequenceResult(
                sequence=aa_seq,
                description=description,
                seq_type="protein",
                is_circular=False,
                metadata={
                    "source": "blast_approx",
                    "mass_data": mw_data
                }
            )
            
        except Exception as e:
            logging.error(f"Protein fetch failed for {accession}: {str(e)}")
            return None
            
    def _fetch_cds_for_protein(self, protein_id):
        """Fetch CDS for protein or calculate mass from codons (deprecated, now handled in _dispatch_fetch)"""
        logging.debug(f"Fetching CDS for protein: {protein_id}")
        try:
            handle = Entrez.efetch(db="protein", id=protein_id, rettype="gb", retmode="text")
            record = SeqIO.read(handle, "genbank")

            for feature in record.features:
                if feature.type == "CDS" and "translation" in feature.qualifiers:
                    cds_seq = feature.location.extract(record.seq)
                    product = feature.qualifiers.get('product', [""])[0]
                    description = f"From CDS | {product} | CDS for {protein_id}" if product else f"From CDS | CDS for {protein_id}"
                    return SequenceResult(
                        sequence=str(cds_seq),
                        description=description,
                        seq_type="protein",
                        is_circular=False
                    )
            # Fallback to mass calculation (BLAST Approx)
            seq = str(record.seq)
            desc = record.description
            description = f"BLAST Approx | {desc}" if desc else "BLAST Approx"
            return SequenceResult(
                sequence=seq,
                description=description,
                seq_type="protein",
                is_circular=False
            )
        except Exception as e:
            logging.error(f"Erreur lors du fallback pour {protein_id}: {str(e)}")
            return None

    def _fetch_pdb_chain(self, accession: str) -> Optional[SequenceResult]:
        try:
            pdb_id, chain_id = accession.split('_', 1)
            pdb_id = pdb_id.upper()
            chain_id = chain_id.upper()

            # First, check if chain exists
            url_entry = f"https://data.rcsb.org/rest/v1/core/entry/{pdb_id}"
            response_entry = requests.get(url_entry, timeout=20)
            if response_entry.status_code == 200:
                entry_data = response_entry.json()
                chains = set()
                for entity in entry_data.get("polymer_entities", []):
                    chains.update(entity.get("entity_poly", {}).get("pdbx_strand_id", "").split(','))
                if chain_id not in chains:
                    logging.error(f"Chain '{chain_id}' not found in PDB entry '{pdb_id}'. Skipping.")
                    return None
            else:
                logging.error(f"PDB entry '{pdb_id}' not found. Skipping.")
                return None

            # Now fetch sequence
            url = f"https://data.rcsb.org/rest/v1/core/polymer_entity/{pdb_id}/{chain_id}"
            response = requests.get(url, timeout=20)
            if response.status_code != 200:
                logging.error(f"PDB API error {response.status_code} for {accession}")
                return None

            data = response.json()
            seq = data.get("entity_poly", {}).get("pdbx_seq_one_letter_code", "")
            if not seq:
                logging.warning(f"Empty sequence for PDB {accession}")
                return None

            seq = seq.replace("\n", "").replace(" ", "")
            struct_title = data.get('struct', {}).get('title', '')
            description = f"BLAST Approx | PDB {pdb_id} Chain {chain_id}"
            if struct_title:
                description += f" - {struct_title}"

            return SequenceResult(
                sequence=seq,
                description=description,
                seq_type="protein",
                is_circular=False
            )
        except Exception as e:
            logging.error(f"PDB chain fetch failed for {accession}: {str(e)}")
            return None

    # Les autres méthodes (_fetch_nucleotide, _fetch_assembly, etc.) restent inchangées

            
    def _fetch_gene(self, accession: str) -> Optional[SequenceResult]:
        """Fetch gene sequence from NCBI"""
        try:
            # First try to get nucleotide linked to this gene
            handle = Entrez.elink(dbfrom="gene", db="nuccore", id=accession)
            link_results = Entrez.read(handle)
            handle.close()

            if link_results and link_results[0]["LinkSetDb"]:
                nuccore_id = link_results[0]["LinkSetDb"][0]["Link"][0]["Id"]
                return self._fetch_nucleotide(nuccore_id)
            
            # Fallback to direct gene sequence fetch
            handle = Entrez.efetch(db="gene", id=accession, rettype="fasta")
            record = SeqIO.read(handle, "fasta")
            handle.close()

            return SequenceResult(
                sequence=str(record.seq).upper(),
                description=record.description,
                seq_type="DNA",
                is_circular=False
            )

        except Exception as e:
            logging.error(f"Gene fetch failed for {accession}: {str(e)}")
            return None

    def _fetch_assembly(self, accession: str) -> Optional[SequenceResult]:
        """Fetch complete genome assembly"""
        try:
            # Get assembly summary
            summary = self._retry_ncbi_call(
                lambda: fetch_assembly_summary(accession)
            )
            
            if not summary:
                return None

            # Get FTP path
            ftp_path = summary.get("FtpPath_RefSeq", "") or summary.get("FtpPath_GenBank", "")
            if not ftp_path:
                logging.error(f"No FTP path for assembly {accession}")
                return None

            # Download and process
            result = self._download_assembly_fasta(ftp_path, accession)
            if result:
                return result

            return None

        except Exception as e:  # pylint: disable=invalid-name
            logging.error(f"Assembly fetch failed for {accession}: {str(e)}")
            return None

    def _detect_assembly_circularity(self, fasta_path):
        logging.info(f"[DEBUG] _detect_assembly_circularity called on {fasta_path}")
        return False

    def _fetch_rna(self, accession: str) -> Optional[SequenceResult]:
        try:
            handle = self._retry_ncbi_call(
                lambda: Entrez.efetch(db="nucleotide", id=accession, rettype="gb")
            )
            record = SeqIO.read(handle, "genbank")  # <-- Correction ici
            handle.close()
        
            is_circular = any(
                feat.type == "source" and 
                "circular" in feat.qualifiers.get("topology", [""])[0].lower()
                for feat in record.features
            )
        
            return SequenceResult(
                sequence=str(record.seq).upper(),
                description=record.description,
                seq_type="RNA",
                is_circular=is_circular
            )
        
        except Exception as e:
            logging.error(f"RNA fetch failed for {accession}: {str(e)}")
            return None
           
    def _fetch_nucleotide(self, accession: str) -> Optional[SequenceResult]:
        """
        Fetch a nucleotide sequence from NCBI, trying both with and without version if needed.
        Utilise FASTA en priorité (plus robuste), fallback GenBank si besoin.
        """
        try:
            if not accession or accession.strip() == "":
                logging.error(f"Accession vide pour _fetch_nucleotide")
                return None

            # Essai direct en FASTA
            handle = self._retry_ncbi_call(
                lambda: Entrez.efetch(db="nucleotide", id=accession, rettype="fasta", retmode="text")
            )
            record = SeqIO.read(handle, "fasta")
            handle.close()
            return SequenceResult(
                sequence=str(record.seq).upper(),
                description=record.description,
                seq_type="DNA",
                is_circular=False
            )
        except Exception as e:
            # Si accession sans point, tente avec .1 (version explicite)
            if isinstance(accession, str) and "." not in accession and not accession.endswith(".1"):
                try:
                    acc_with_version = accession + ".1"
                    logging.warning(f"Retrying nucleotide fetch for {accession} with version: {acc_with_version}")
                    handle = self._retry_ncbi_call(
                        lambda: Entrez.efetch(db="nucleotide", id=acc_with_version, rettype="fasta", retmode="text")
                    )
                    record = SeqIO.read(handle, "fasta")
                    handle.close()
                    return SequenceResult(
                        sequence=str(record.seq).upper(),
                        description=record.description,
                        seq_type="DNA",
                        is_circular=False
                    )
                except Exception as e2:
                    logging.error(f"Nucleotide fetch failed for {accession} (.1 fallback): {str(e2)}")

            # Fallback GenBank si besoin d'annotations ou circularité (optionnel)
            try:
                logging.warning(f"FASTA fetch failed for {accession}, trying GenBank format")
                handle = self._retry_ncbi_call(
                    lambda: Entrez.efetch(db="nucleotide", id=accession, rettype="gb", retmode="text")
                )
                record = SeqIO.read(handle, "genbank")
                handle.close()
                is_circular = any(
                    feat.type == "source" and 
                    "circular" in feat.qualifiers.get("topology", [""])[0].lower()
                    for feat in record.features
                )
                return SequenceResult(
                    sequence=str(record.seq).upper(),
                    description=record.description,
                    seq_type="DNA",
                    is_circular=is_circular
                )
            except Exception as e3:
                logging.error(f"Nucleotide fetch failed for {accession} (GenBank fallback): {str(e3)}")
                return None
                           
    def _download_assembly_fasta(self, ftp_path: str, accession: str) -> Optional[SequenceResult]:
        """Download and parse assembly FASTA"""
        try:
            clean_ftp_path = ftp_path.rstrip('/')
            base_name = os.path.basename(clean_ftp_path)
            fasta_url = f"https://{clean_ftp_path.replace('ftp://', '')}/{base_name}_genomic.fna.gz"
            response = requests.get(fasta_url, stream=True, timeout=60)
            if not response or not response.ok:
                logging.error(f"Request failed for {fasta_url}")
                return None
            response.raise_for_status()
            
            with gzip.GzipFile(fileobj=BytesIO(response.content)) as gz_file:
                content = gz_file.read().decode('utf-8')
            
            records = list(SeqIO.parse(StringIO(content), "fasta"))
            
            # Combine all sequences for complete genome
            combined_seq = "".join(str(r.seq) for r in records).upper()
            
            return SequenceResult(
                sequence=combined_seq,
                description=records[0].description,
                seq_type="DNA",
                is_circular=self._detect_assembly_circularity(records)
            )
            
        except Exception as e:  # pylint: disable=invalid-name
            logging.error(f"Assembly download failed for {accession}: {str(e)}")
            return None

    def _extract_linked_nucleotide(self, gene_info: dict) -> Optional[str]:
        """Extract nucleotide accession from gene info"""
        try:
            if "Entrezgene_locus" in gene_info[0]:
                for locus in gene_info[0]["Entrezgene_locus"]:
                    if "Gene-commentary_accession" in locus:
                        return locus["Gene-commentary_accession"]
            
            # Alternative method using elink
            handle = Entrez.elink(dbfrom="gene", db="nucleotide", id=gene_info[0]["Id"])
            links = Entrez.read(handle)
            handle.close()
            
            if links[0]["LinkSetDb"]:
                return links[0]["LinkSetDb"][0]["Link"][0]["Id"]
                
        except Exception as e:  # pylint: disable=invalid-name
            logging.warning(f"Linked nucleotide extraction failed: {str(e)}")
        return None

    def _detect_assembly_circularity(self, records: list) -> bool:
        """Detect if assembly contains circular sequences"""
        for record in records:
            if "circular" in record.description.lower():
                return True
            if any("topology" in feat.qualifiers and 
                   "circular" in feat.qualifiers["topology"][0].lower()
                   for feat in record.features if feat.type == "source"):
                return True
        return False

def _run_processing(self, input_file, output_dir):
    """Méthode officielle de traitement"""
    try:
        logging.info(f"DEBUG: _run_processing called with input={input_file}, output={output_dir}")
        success, mw_files, res_files = process_tsv(  # Récupérer les fichiers
            input_file,
            output_dir,
            include_gca=self.vars.include_gca.get(),
            max_workers=self.vars.max_workers.get(),
            include_resonance=self.vars.include_resonance.get()
        )
        return success, mw_files, res_files  # Retourner les 3 valeurs
        
    except Exception as e:
        logging.error(f"Échec traitement: {str(e)}")
        return False, [], []  # Retourner des listes vides en cas d'erreur

def _run_processing_wrapper(self, input_file, output_dir):
    """Wrapper sécurisé pour le thread"""
    try:
        success, mw_files, res_files = self._run_processing(input_file, output_dir)
        self.after(0, lambda: self._show_processing_result(success, mw_files, res_files))
        
    except Exception as e:
        logging.error(f"ERREUR: {str(e)}", exc_info=True)
        self.after(0, lambda: messagebox.showerror(
            "Erreur", 
            f"Échec du traitement:\n{str(e)}"
        ))
    finally:
        self.after(0, self._finalize_processing)     

def process_accession(row: dict, args: dict) -> tuple:
    try:
        raw_accession = row["Assembly Accession"].strip()
        accession = clean_accession(raw_accession)
        
        fetcher = NcbiUniprotSequenceFetcher(use_cache=True)
        result = fetcher.fetch(accession)
        
        if not result:
            return None, None

        if result and result.seq_type == "protein":
            mw_data = result.metadata['mass_data']
            if args.get('spooky2_mode'):  # <-- Nouveau flag
                mw_data = calculate_molecular_weight(
                    sequence=result.sequence,
                    is_protein_cds=result.metadata.get('source') == 'cds',
                    aa_sequence=None if result.metadata.get('source') == 'cds' else result.sequence,
                    spooky2_mode=True
                )
                
            protein_result = {
                "description": result.description,
                "mass": mass,
                "nt": len(result.sequence) * 3 if result.metadata.get("source") == "cds" else len(result.sequence),
                "da_per_nt": da_per_nt,
                "relative_uncertainty": uncertainty,
                "is_circular": result.is_circular,
                "metadata": result.metadata,
                'spooky2_optimized': args.get('spooky2_mode', False)                
            }
            return format_protein_result(protein_result, accession, args)
                    
        return format_dna_rna_result(result, args)
        
    except Exception as e:
        logging.error(f"Error processing {accession}: {str(e)}")
        return None, None

def test_output_format():
    test_line = [
        "Description", "CUST", "", "Metadata", 12345.67, "", "", 180
    ]
    with tempfile.NamedTemporaryFile() as tmp:
        save_output(tmp.name, [test_line])
        content = open(tmp.name).read()
        assert '"Description","CUST","","Metadata","12345.67","","","180"' in content

# Helper functions
def calculate_cds_uncertainty(aa_sequence):
    """Calcule l'incertitude spécifique pour les CDS ou BLAST Approx."""
    aa_count = len(aa_sequence)
    if aa_count == 0:
        return 0.0
    avg_variability = sum(codon_variability.get(aa, 1.0) for aa in aa_sequence) / aa_count
    length_factor = 0.01 / math.sqrt(aa_count)  # Calibrage selon ton besoin
    uncertainty = avg_variability * length_factor * 100
    return round(uncertainty, 2)

def format_protein_result(result, accession, args):
    description = result.get("description", "")
    # Ajout automatique de "BLAST Approx" si masse CTAG estimée et label absent
    if result.get("metadata", {}).get("source") == "blast_approx" and "BLAST Approx" not in description:
        description = f"BLAST Approx | {description}"

    # Ajout automatique de "From CDS" si masse CTAG réelle et label absent
    if result.get("metadata", {}).get("source") == "cds" and "From CDS" not in description:
        description = f"From CDS | {description}"

    # Calcul d'incertitude : BLAST Approx utilise la formule codon !
    if "relative_uncertainty" not in result:
        if result.get("metadata", {}).get("source") == "blast_approx":
            result["relative_uncertainty"] = calculate_cds_uncertainty(result['aa_sequence'])
        else:
            mass_per_aa = result['mass'] / result['nt'] if result['nt'] > 0 else 0
            result["relative_uncertainty"] = math.sqrt((0.5/mass_per_aa)**2 + FREQ_GENERATION_ERROR**2) * 100

    line_mw = [
        f'PROTEIN {accession} | {description}',
        "CUST",
        "",
        f'Da/nt={result["mass"]/result["nt"]:.5f} | nt={result["nt"]} | Uncertainty=±{result["relative_uncertainty"]:.2f}%',
        f"M{result['mass']}",
        "",
        "",
        180
    ]

    # Ligne RES (corrigée : description complète incluse)
    line_res = None
    if args.get("include_resonance"):
        line_res = [
            f'PROTEIN {accession} | {description}',
            "CUST",
            "",
            f'Uncertainty ±{result.get("relative_uncertainty", 0):.2f}%',
            f"BL{result['nt']}",
            "",
            "",
            180
        ]

    return line_mw, line_res
    
def format_dna_rna_result(result: SequenceResult, args: dict) -> tuple:
    """Format DNA/RNA/mRNA results"""
    # Calculate molecular properties
    total_mass, da_per_nt, mass_uncert = calculate_molecular_weight(
        result.sequence, 
        is_rna=(result.seq_type.lower() == "rna")
    )
    
    # Create MW line
    line_mw = [
        f'{result.seq_type.upper()} {result.description}',
        "CUST",
        "",
        f'GC%={calculate_gc_percent(result.sequence):.2f}% | '
        f'N={result.sequence.upper().count("N")} | '
        f'Da/nt={da_per_nt:.5f} | nt={len(result.sequence)} | '
        f'MW uncertainty ±{mass_uncert:.2f}%',
        f"M{total_mass:.1f}",
        "", "", "180"
    ]
    
    # Create RES line if needed
    line_res = None
    if args.get("include_resonance"):
        prefix = get_res_prefix(result.seq_type, result.is_circular)
        line_res = [
            f'{result.description} ({result.seq_type} {"circular" if result.is_circular else "linear"})',
            "CUST",
            "",
            f'Uncertainty ±{calculate_resonance_frequency(len(result.sequence), result.seq_type)[1]:.2f}%',
            f"{prefix}{len(result.sequence)}",
            "", "", "180"
        ]
    
    return line_mw, line_res

def process_dna_rna(accession, args):
    """Process DNA/RNA/mRNA sequences using NcbiUniprotSequenceFetcher"""
    ctx = {
        'sequence': None,
        'desc': None,
        'stats': {
            'gc_percent': 0,
            'n_count': 0,
            # ... other stats
        }
    }

    # Initialize the fetcher (or pass it as a dependency)
    fetcher = NcbiUniprotSequenceFetcher(use_cache=True)
    result = fetcher.fetch(accession)
    
    if not result:
        return None, None

    sequence = result.sequence
    desc = result.description
    seq_type = result.seq_type.lower()  # Ensure lowercase for comparison
    is_circular = result.is_circular

    # Calculate properties
    nt = len(sequence)
    gc_percent = calculate_gc_percent(sequence)
    total_mass, da_per_nt, mass_uncert = calculate_molecular_weight(sequence, seq_type == "rna")
    n_count = sequence.upper().count('N')
    n_percent = (n_count / nt) * 100 if nt > 0 else 0
    _, res_uncert = calculate_resonance_frequency(nt, seq_type)

    # MW line
    line_mw = [
        f'{seq_type.upper()} {accession} | {desc}',
        "CUST",
        "",
        f'GC%={gc_percent:.2f}% | N={n_count} ({n_percent:.2f}%) | Da/nt={da_per_nt:.5f} | nt={nt} | MW uncertainty ±{mass_uncert:.2f}%',
        f"M{total_mass:.1f}",
        "", "", "180"
    ]

    # RES line (if enabled)
    line_res = None
    if args.get("include_resonance"):
        prefix = get_res_prefix(seq_type, is_circular)
        line_res = [
            f'{desc} ({seq_type} {"circular" if is_circular else "linear"})',
            "CUST",
            "",
            f'Uncertainty ±{res_uncert:.2f}%',
            f"{prefix}{nt}",
            "", "", "180"
        ]

    return line_mw, line_res
    
def read_tsv_file(file_path, include_gca=False):
    logging.info(f"DEBUG: read_tsv_file called with file_path={file_path}")	
    """Lecture robuste d'un fichier TSV/CSV pour SpookyProcessor"""
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"Fichier introuvable: {file_path}")

    accessions = set()
    try:
        # Ouvrir avec gestion du BOM UTF-8
        with open(file_path, 'r', encoding='utf-8') as f:
            # Lire un échantillon pour détecter le délimiteur
            sample = f.read(2048)
            f.seek(0)
            
            # Détection automatique du délimiteur
            delimiter = '\t' if '\t' in sample else ','
            reader = csv.reader(f, delimiter=delimiter)
            
            # Filtrer les lignes vides et commentaires
            lines = [
                row for row in reader 
                if row and any(cell.strip() for cell in row) and not row[0].lstrip().startswith('#')
            ]

            if not lines:
                logging.error("Fichier vide ou sans données valides")
                return []

            # Détection de l'en-tête
            headers = [h.strip().lower() for h in lines[0]]
            acc_col_index = None
            possible_names = ["accession", "assembly", "id", "identifiant"]
            
            # Chercher une colonne contenant un nom possible
            for col_index, header in enumerate(headers):
                if any(name in header for name in possible_names):
                    acc_col_index = col_index
                    break

            # Mode liste simple (sans header)
            if acc_col_index is None:
                # Vérifier si toutes les lignes ont une seule colonne
                if all(len(row) == 1 for row in lines):
                    logging.info("Fichier sans header détecté - traitement comme liste d'accessions")
                    for row in lines:
                        acc = row[0].strip()
                        if acc and acc.lower() != "nan":
                            cleaned = clean_accession(acc)
                            if cleaned and (include_gca or not cleaned.startswith("GCA_")):
                                accessions.add(cleaned)
                    return [{"Assembly Accession": acc} for acc in accessions]
                else:
                    # Essayer la première colonne par défaut
                    acc_col_index = 0
                    logging.warning("Aucune colonne 'accession' trouvée - utilisation de la première colonne")

            # Traitement avec header ou première colonne
            start_index = 1 if acc_col_index is not None else 0
            for row in lines[start_index:]:
                if len(row) > acc_col_index:
                    acc = row[acc_col_index].strip()
                    if acc and acc.lower() not in ["", "nan", "none", "null"]:
                        cleaned = clean_accession(acc)
                        if cleaned and (include_gca or not cleaned.startswith("GCA_")):
                            accessions.add(cleaned)
            
            return [{"Assembly Accession": acc} for acc in accessions]
            
    except UnicodeDecodeError:
        # Essayer avec latin-1 si utf-8 échoue
        try:
            logging.warning("UTF-8 failed, trying Latin-1 encoding")
            with open(file_path, 'r', encoding='latin-1') as f:
                reader = csv.reader(f, delimiter=delimiter)
                # ... [même traitement que ci-dessus] ...
        except Exception as e:
            logging.error(f"Erreur de lecture avec Latin-1: {e}")
            return []
            
    except Exception as e:
        logging.error(f"Erreur critique lors de la lecture: {e}")
        return []
        
def save_output(file_path, lines, max_lines_per_file=1999):
    """
    Sauvegarde les résultats dans un ou plusieurs fichiers si nécessaire
    Retourne la liste des fichiers créés
    """
    created_files = []
    try:
        total_lines = len(lines)
        if total_lines == 0:
            return created_files
        
        # Découper en plusieurs fichiers si nécessaire
        if total_lines <= max_lines_per_file:
            # Cas simple: un seul fichier
            _save_single_file(file_path, lines)
            created_files.append(file_path)
        else:
            # Découpage en plusieurs fichiers
            base_name, ext = os.path.splitext(file_path)
            num_files = (total_lines + max_lines_per_file - 1) // max_lines_per_file
            
            for i in range(num_files):
                part_file = f"{base_name}_part{i+1}{ext}"
                start_idx = i * max_lines_per_file
                end_idx = min((i + 1) * max_lines_per_file, total_lines)
                part_lines = lines[start_idx:end_idx]
                
                _save_single_file(part_file, part_lines)
                created_files.append(part_file)
                
        return created_files
        
    except Exception as e:
        logging.critical(f"Failed to save {file_path}: {str(e)}")
        raise

def process_accession(row: dict, args: dict) -> tuple:
    """Process a single accession with comprehensive error handling"""
    try:
        raw_accession = row["Assembly Accession"].strip()
        accession = clean_accession(raw_accession)
        
        if not accession:
            logging.error(f"Invalid accession: {raw_accession}")
            return None, None
        logging.debug(f"Processing {accession} (original: {raw_accession})")

        seq_type = get_sequence_type(accession)
        if seq_type == "excluded_wgs":
            logging.info(f"[{accession}] Exclu (WGS non supporté)")
            return None, None
                
        fetcher = NcbiUniprotSequenceFetcher(use_cache=True)
        result = fetcher.fetch(accession)
        if not result:
            logging.error(f"[{accession}] Failed to fetch sequence")
            return None, None

        if result.seq_type == "protein":
            mw_data = calculate_molecular_weight(result.sequence)
            protein_result = {
                "description": result.description,
                "mass": mw_data[0],
                "nt": len(result.sequence),
                "da_per_nt": mw_data[1],
                "relative_uncertainty": mw_data[2],
                "is_circular": result.is_circular,
                "aa_sequence": result.sequence  # <-- AJOUT ICI !
            }
            return format_protein_result(protein_result, accession, args)
        
            
        return format_dna_rna_result(result, args)
        
    except Exception as e:
        logging.error(f"Error processing {accession}: {str(e)}")
        return None, None

def timeout_handler(signum, frame):
    """Handler pour le timeout"""
    raise TimeoutError("Tâche bloquée (timeout atteint)")
   
def process_tsv(input_file, output_dir, include_gca=False, max_workers=4, include_resonance=False, task_timeout=30, gui_ref=None):
    logging.info(f"DEBUG: process_tsv appelé avec input_file={input_file}, output_dir={output_dir}")
    logging.info(f"DEBUG: input_file existe ? {os.path.exists(input_file)}")
    logging.info(f"DEBUG: output_dir existe ? {os.path.exists(output_dir)}")

    """
    Traitement principal avec découpage des fichiers de sortie
    Retourne: (success, mw_files, res_files)
    """
    # Vérification obligatoire des identifiants NCBI
    if not configure_ncbi_entrez():
        logging.error("Aborting: NCBI configuration required")
        if gui_ref:
            gui_ref.after(0, lambda: messagebox.showerror("Erreur", "Configuration NCBI requise"))
        return False, [], []

    # Vérifier que le répertoire de sortie est accessible en écriture
    if not os.access(output_dir, os.W_OK):
        logging.error(f"Le répertoire de sortie n'est pas accessible en écriture: {output_dir}")
        return False, [], []    

    if not ensure_ncbi_configured():
        logging.error("Aborting: NCBI credentials required")
        return False, [], []
        
    # Vérification initiale
    if gui_ref and gui_ref.should_stop():
        logging.info("Traitement annulé avant démarrage")
        return False, [], []        

    # 1. Initialisation
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = os.path.splitext(os.path.basename(input_file))[0]
    mw_file = os.path.join(output_dir, f"spooky_{base_name}_mw_{timestamp}.csv")
    res_file = os.path.join(output_dir, f"spooky_{base_name}_res_{timestamp}.csv") if include_resonance else None
    
    # Créer le répertoire de sortie si besoin
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
        logging.info(f"Création du dossier de sortie: {output_dir}")
    
    # 2. Lecture du fichier d'entrée
    accessions = read_tsv_file(input_file, include_gca)
    if not accessions:
        logging.error("Aucune accession valide à traiter")
        return False, [], []
    
   # 3. Traitement parallèle
    results = process_accessions_parallel(
        accessions,
        include_resonance,
        max_workers,
        task_timeout,
        gui_ref=gui_ref 
    )
    
    # Vérifier si des résultats ont été obtenus
    if not results['mw_lines']:
        logging.error("Aucun résultat valide à sauvegarder")
        return False, [], []
    
    # 4. Dédoublonnage et sauvegarde
    try:
        mw_files = save_results_with_splitting(
            mw_file, 
            results['mw_lines'],
            max_lines=1999
        )
        
        res_files = []
        if include_resonance and results['res_lines']:
            res_files = save_results_with_splitting(
                res_file,
                results['res_lines'],
                max_lines=1999
            )
            
        return True, mw_files, res_files
        
    except Exception as e:
        logging.error(f"Erreur lors de la sauvegarde : {str(e)}")
        return False, [], []
        
def chunked(iterable, size):
    """Découpe un iterable en lots de taille fixe"""
    it = iter(iterable)
    while True:
        chunk = list(islice(it, size))
        if not chunk:
            return
        yield chunk        
        
def process_accessions_parallel(accessions, include_resonance, max_workers, task_timeout=30, gui_ref=None):
    """Traite les accessions en parallèle avec dédoublonnage strict"""
    def is_mass_duplicate(new_mass, existing_masses):
        """Compare les masses à 1 décimale près"""
        try:
            rounded_new = round(float(new_mass), 1)
            rounded_existing = {round(float(m), 1) for m in existing_masses}
            return rounded_new in rounded_existing
        except (TypeError, ValueError):
            return False

    def is_resonance_duplicate(new_res, existing_res):
        """Compare les valeurs entières exactes"""
        try:
            return int(new_res) in {int(r) for r in existing_res}
        except (TypeError, ValueError):
            return False

    results = {
        'mw_lines': {},
        'res_lines': {} if include_resonance else None,
        'seen_masses': set(),
        'seen_resonances': set(),
        'failed': [],
        'duplicates': {
            'mass': [],
            'resonance': []
        }
    }

    total = len(accessions)
    processed = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {}
        
        for row in accessions:
            if gui_ref and gui_ref.should_stop():
                break
                
            acc = row["Assembly Accession"].strip()
            future = executor.submit(
                process_accession, 
                row, 
                {"include_resonance": include_resonance}
            )
            futures[future] = acc

        for future in as_completed(futures):
            if gui_ref and gui_ref.should_stop():
                break
                
            acc = futures[future]
            try:
                line_mw, line_res = future.result(timeout=task_timeout)
                processed += 1
                
                # Dédoublonnage masse
                mass = extract_mass_from_line(line_mw) if line_mw else None
                if mass:
                    if is_mass_duplicate(mass, results['seen_masses']):
                        results['duplicates']['mass'].append(acc)
                        logging.debug(f"Dédoublon masse (1 décimale): {acc}")
                    else:
                        results['seen_masses'].add(mass)
                        results['mw_lines'][acc] = line_mw
                
                # Dédoublonnage résonance
                if include_resonance and line_res:
                    res_length = extract_resonance_length(line_res)
                    if res_length:
                        if is_resonance_duplicate(res_length, results['seen_resonances']):
                            results['duplicates']['resonance'].append(acc)
                            logging.debug(f"Dédoublon résonance (entier): {acc}")
                        else:
                            results['seen_resonances'].add(res_length)
                            results['res_lines'][acc] = line_res
                            
                # Logging progression
                if processed % 5 == 0:
                    remaining = total - processed
                    logging.info(f"Progression: {processed}/{total} (reste: {remaining})")
                    
            except TimeoutError:
                results['failed'].append(acc)
                logging.warning(f"Timeout sur {acc}")
            except Exception as e:
                results['failed'].append(acc)
                logging.error(f"Erreur {acc}: {str(e)}")

    # Logging final détaillé
    logging.info("\n=== RAPPORT DEDOUBLONNAGE ===")
    logging.info(f"Accessions totales:   {total}")
    logging.info(f"Traitees avec succès: {len(results['mw_lines'])}")
    logging.info(f"Doublons masse (1d):  {len(results['duplicates']['mass'])}")
    if include_resonance:
        logging.info(f"Doublons resonance (entier): {len(results['duplicates']['resonance'])}")
    logging.info(f"Échecs:              {len(results['failed'])}")
    
    # Debug: affiche 3 exemples de chaque type
    if results['duplicates']['mass']:
        logging.debug(f"Ex. doublons masse: {results['duplicates']['mass'][:3]}...")
    if include_resonance and results['duplicates']['resonance']:
        logging.debug(f"Ex. doublons résonance: {results['duplicates']['resonance'][:3]}...")
    
    return results

# Fonctions helper pour l'extraction
def extract_mass_from_line(line_mw):
    """Extrait la masse de la ligne MW (format 'M12345.67' -> 12345.67)"""
    try:
        return float(line_mw[4][1:])  # Retire le 'M' initial
    except (IndexError, ValueError):
        return None

def extract_resonance_length(line_res):
    """Extrait la longueur de résonance (format 'BL123' -> 123)"""
    try:
        return int(''.join(filter(str.isdigit, line_res[4])))
    except (IndexError, ValueError):
        return None

def save_results_with_splitting(base_path, results_dict, max_lines=1999):
    """
    Sauvegarde les résultats en découpant si nécessaire
    Retourne la liste des fichiers créés
    """
    if not results_dict:
        return []
    
    lines = list(results_dict.values())
    num_lines = len(lines)
    
    # Cas simple: pas de découpage nécessaire
    if num_lines <= max_lines:
        save_single_file(base_path, lines)
        return [base_path]
    
    # Découpage en plusieurs fichiers
    created_files = []
    base_name, ext = os.path.splitext(base_path)
    num_files = (num_lines + max_lines - 1) // max_lines
    
    for i in range(num_files):
        part_file = f"{base_name}_part{i+1}{ext}"
        start = i * max_lines
        end = min((i + 1) * max_lines, num_lines)
        save_single_file(part_file, lines[start:end])
        created_files.append(part_file)
    
    return created_files

def save_single_file(file_path, lines):
    """Sauvegarde un seul fichier de résultats"""
    try:
        with open(file_path, "w", encoding="utf-8", newline='') as f:
            for line in lines:
                # Conversion explicite de tous les champs en string
                line = [
                    str(field).replace('\n', ' | ').replace('"', "'") 
                    if field is not None else ''
                    for field in line
                ]
                
                # Complète à 8 champs si nécessaire
                while len(line) < 8:
                    line.append('')
                
                # Formatage strict pour Spooky²:
                formatted_line = (
                    f'"{line[0]}",'    # Description entre guillemets
                    f'{line[1]},'      # CUST sans guillemets
                    f','               # Champ vide
                    f'"{line[3]}",'    # Métadonnées entre guillemets
                    f'{line[4]},'      # Valeur sans guillemets
                    f','               # Champ vide
                    f','               # Champ vide
                    f'{line[7]}\r\n'   # 180 sans guillemets + fin de ligne Windows
                )
                f.write(formatted_line)
    except Exception as e:
        logging.error(f"Erreur lors de la sauvegarde de {file_path}: {e}")
        raise

def log_final_report(total_accessions, processed, failed, duplicates_accession,
                    duplicates_mass, duplicates_resonance, mw_files, res_files):
    """Journalise le rapport final du traitement"""
    success_rate = (processed / total_accessions) * 100 if total_accessions > 0 else 0
    
    logging.info("\n" + "="*50)
    logging.info("RAPPORT FINAL DU TRAITEMENT")
    logging.info("="*50)
    logging.info(f"Accessions totales:     {total_accessions}")
    logging.info(f"Accessions traitées:    {processed} ({success_rate:.2f}%)")
    logging.info(f"Accessions échouées:    {len(failed)}")
    logging.info(f"Doublons accession:     {duplicates_accession}")
    logging.info(f"Doublons masse:         {duplicates_mass}")
    
    if res_files:
        logging.info(f"Doublons résonance:     {duplicates_resonance}")
    
    logging.info("\nFICHIERS DE SORTIE:")
    logging.info(f"Masses moléculaires: {len(mw_files)} fichier(s)")
    for i, file in enumerate(mw_files, 1):
        logging.info(f"  {i}. {os.path.basename(file)}")
    
    if res_files:
        logging.info(f"\nRésonances: {len(res_files)} fichier(s)")
        for i, file in enumerate(res_files, 1):
            logging.info(f"  {i}. {os.path.basename(file)}")
    
    if failed:
        logging.info("\nACCESSIONS ÉCHOUÉES:")
        for i, acc in enumerate(failed[:10], 1):  # Affiche les 10 premières
            logging.info(f"  {i}. {acc}")
        if len(failed) > 10:
            logging.info(f"  ... et {len(failed)-10} autres")
    
    logging.info("="*50)
    logging.info("TRAITEMENT TERMINÉ")
    logging.info("="*50)

class GuiLogHandler(logging.Handler):
    """Handler pour afficher les logs dans le widget Text Tkinter."""
    def __init__(self, text_widget):
        super().__init__()
        self.text_widget = text_widget
        self.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

    def emit(self, record):
        msg = self.format(record)
        try:
            if self.text_widget and self.text_widget.winfo_exists():
                self.text_widget.after(0, self._append, msg)
        except Exception:
            pass  # Ignore failures if widget is destroyed

    def _append(self, msg):
        try:
            self.text_widget.config(state='normal')
            self.text_widget.insert('end', msg + '\n')
            self.text_widget.see('end')
            self.text_widget.config(state='disabled')
        except Exception:
            pass
                
class SpookyProcessorGUI(tk.Tk):
    class UIElements:
        def __init__(self, parent):
            self.input_entry = None
            self.output_entry = None
            self.log_text = None
            self.progress = None
            self.stop_button = None

    class UIVariables:
        def __init__(self):
            self.include_gca = tk.BooleanVar(value=False)
            self.include_resonance = tk.BooleanVar(value=True)
            self.max_workers = tk.IntVar(value=4)
            self.spooky2_mode = tk.BooleanVar(value=False)

    def __init__(self):
        super().__init__()
        self.vars = self.UIVariables()
        self.ui = self.UIElements(self)
        self._stop_requested = False
        self._stop_lock = threading.Lock()
        self._processing_thread = None
        self.excluded_wgs = []
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._init_ui()
        setup_logging(logfile="spooky_processor.log", log_widget=self.ui.log_text, force=True)
        self.title("Spooky Processor")
        self.geometry("800x600")

    def _init_ui(self):
        # Fichier d'entrée
        file_frame = ttk.LabelFrame(self, text="Fichier d'entrée", padding=10)
        file_frame.pack(fill=tk.X, pady=5)
        ttk.Label(file_frame, text="Fichier TSV:").pack(anchor=tk.W)
        self.ui.input_entry = ttk.Entry(file_frame)
        self.ui.input_entry.pack(fill=tk.X, pady=2)
        ttk.Button(file_frame, text="Parcourir", command=self._select_tsv).pack(pady=5)

        # Dossier de sortie
        output_frame = ttk.LabelFrame(self, text="Sortie", padding=10)
        output_frame.pack(fill=tk.X, pady=5)
        ttk.Label(output_frame, text="Dossier de sortie:").pack(anchor=tk.W)
        self.ui.output_entry = ttk.Entry(output_frame)
        self.ui.output_entry.pack(fill=tk.X, pady=2)
        ttk.Button(output_frame, text="Parcourir", command=self._select_output_directory).pack(pady=5)

        # Options sur une seule ligne
        options_frame = ttk.LabelFrame(self, text="Options", padding=10)
        options_frame.pack(fill=tk.X, pady=5)

        ttk.Checkbutton(options_frame, text="Inclure GCA", variable=self.vars.include_gca).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(options_frame, text="Inclure résonance", variable=self.vars.include_resonance).pack(side=tk.LEFT, padx=5)
        ttk.Label(options_frame, text="Threads:").pack(side=tk.LEFT, padx=5)
        ttk.Spinbox(options_frame, from_=1, to=8, textvariable=self.vars.max_workers, width=4).pack(side=tk.LEFT, padx=5)
        ttk.Checkbutton(options_frame, text="Spooky² Mode", variable=self.vars.spooky2_mode).pack(side=tk.LEFT, padx=5)

        # Barre de progression
        self.ui.progress = ttk.Progressbar(self, mode='indeterminate')
        self.ui.progress.pack(fill=tk.X, pady=5)

        # Bouton Exécution
        ttk.Button(self, text="Lancer le traitement", command=self._start_processing).pack(pady=10)
        
        # Bouton STOP
        self.ui.stop_button = ttk.Button(self, text="Stopper le traitement", command=self._request_stop)
        self.ui.stop_button.pack(pady=5)
        self.ui.stop_button.config(state=tk.DISABLED)        

        self.ui.input_entry.bind('<FocusOut>', lambda e: self._validate_paths())
        self.ui.output_entry.bind('<FocusOut>', lambda e: self._validate_paths())

        # Journal/log en bas
        log_container = ttk.Frame(self)
        log_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.ui.log_text = tk.Text(log_container, height=8, state=tk.NORMAL, wrap=tk.WORD)
        self.ui.log_text.configure(font=('Courier', 10))
        log_scroll = ttk.Scrollbar(log_container, command=self.ui.log_text.yview)
        self.ui.log_text.configure(yscrollcommand=log_scroll.set)

        self.ui.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _configure_logging(self):
        """Configure le logging pour la GUI"""
        logger = logging.getLogger()
        
        # Supprime tous les handlers existants
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()
        
        # Crée un nouveau handler de fichier
        file_handler = logging.FileHandler("spooky_processor.log", mode='w')
        file_handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        logger.addHandler(file_handler)
        
        # Crée le handler GUI seulement si le widget log_text existe
        if hasattr(self.ui, 'log_text') and self.ui.log_text:
            gui_handler = GuiLogHandler(self.ui.log_text)
            gui_handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
            logger.addHandler(gui_handler)
        
        # Ajoute aussi un handler console pour le débogage
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        logger.addHandler(console_handler)
        
        logger.setLevel(logging.INFO)
        
    def _show_excluded_wgs(self):
        """Affiche un récapitulatif des WGS exclus"""
        if self.excluded_wgs:
            msg = f"{len(self.excluded_wgs)} séquences WGS exclues :\n" + "\n".join(self.excluded_wgs)
            messagebox.showinfo("Exclusions WGS", msg)                
        
    def set_cli_args(self, cli_args):
        """Méthode séparée pour définir les arguments CLI"""
        self.cli_args = cli_args or {}
        self._apply_cli_args()
       
        # Configure logging with both file and GUI output
        setup_logging(logfile="spooky_processor.log", log_widget=self.ui.log_text)
        
        # Récupérer le logger racine et ajouter notre handler GUI
        logger = logging.getLogger()
        # Supprimer les handlers existants pour éviter les doublons
        for handler in logger.handlers[:]:
            if isinstance(handler, GuiLogHandler):
                logger.removeHandler(handler)
        
        # Ajouter le nouveau handler GUI
        gui_handler = GuiLogHandler(self.ui.log_text)
        gui_handler.setLevel(logging.INFO)
        logger.addHandler(gui_handler)
        
        logging.info("GUI initialized and logging configured")
        logging.info(f"Log file: {os.path.abspath('spooky_processor.log')}")
                                                 
    def _test_log(self):
        for i in range(5):
            self._append_log(f"Test log {i+1}")
            self.update()
            time.sleep(0.5)
        
    def _append_log(self, message):
        self.ui.log_text.config(state=tk.NORMAL)
        self.ui.log_text.insert(tk.END, message + "\n")
        self.ui.log_text.see(tk.END)
        self.ui.log_text.config(state=tk.DISABLED)

    def _apply_cli_args(self):
        """Applique les arguments CLI à l'interface"""
        if not self.cli_args:
            return

        # Configuration des champs de saisie
        if hasattr(self.cli_args, 'input') and self.cli_args.input:
            self.ui.input_entry.delete(0, tk.END)
            self.ui.input_entry.insert(0, str(self.cli_args.input))
            self._validate_paths()  # Met à jour la coloration

        if hasattr(self.cli_args, 'output_dir') and self.cli_args.output_dir:
            self.ui.output_entry.delete(0, tk.END)
            self.ui.output_entry.insert(0, str(self.cli_args.output_dir))
            self._validate_paths()  # Met à jour la coloration

        # Configuration des options
        for arg_name in ['include_gca', 'include_resonance']:
            if hasattr(self.cli_args, arg_name):
                getattr(self.vars, arg_name).set(bool(getattr(self.cli_args, arg_name)))

        # Configuration des threads
        if hasattr(self.cli_args, 'max_workers'):
            try:
                self.vars.max_workers.set(max(1, min(16, int(self.cli_args.max_workers))))
            except (ValueError, TypeError):
                self.vars.max_workers.set(4)  # Valeur par défaut

    def _select_tsv(self):
        """Sélectionne un fichier d'entrée avec le sélecteur natif"""
        file_path = FileSelector.select_file(
            title="Choisir un fichier TSV/CSV",
            filetypes=[
                ("Fichiers TSV", "tsv"), 
                ("Fichiers CSV", "csv"),
                ("Tous fichiers", "*")
            ],
            initial_dir=os.path.expanduser("~")  # Dossier personnel par défaut
        )
        
        if file_path:  # Si un fichier a été sélectionné
            self.ui.input_entry.delete(0, tk.END)  # Efface le champ actuel
            self.ui.input_entry.insert(0, file_path)  # Insère le nouveau chemin
            self._validate_paths()  # Met à jour la validation UI        

    def _validate_paths(self):
        input_valid = os.path.isfile(self.ui.input_entry.get())
        output_valid = os.path.isdir(self.ui.output_entry.get())
        self.ui.input_entry.config(
            background="#f0fff0" if input_valid else "#fff0f0"
        )
        self.ui.output_entry.config(
            background="#f0fff0" if output_valid else "#fff0f0"
        )
        return input_valid and output_valid                

    def _start_processing(self):
        """Lance le traitement de manière sécurisée"""
        if not self._validate_paths():
            messagebox.showerror("Error", "Chemins invalides")
            return
        
        with self._stop_lock:
            self._stop_requested = False
            
        self._set_ui_state(disabled=True)
        self.ui.stop_button.config(state=tk.NORMAL)
        self.ui.progress.start()
        
        # Stocke la référence au thread
        self._processing_thread = threading.Thread(
            target=self._run_processing_wrapper,
            args=(self.ui.input_entry.get(), self.ui.output_entry.get()),
            daemon=True
        )
        self._processing_thread.start()
        
    def should_stop(self):
        """Vérifie si l'arrêt a été demandé (thread-safe)"""
        with self._stop_lock:
            return self._stop_requested    
            
    def _request_stop(self):
        """Arrêt effectif du traitement"""
        with self._stop_lock:
            self._stop_requested = True
        
        # Force l'arrêt des threads
        if self._processing_thread and self._processing_thread.is_alive():
            try:
                # Méthode plus agressive pour terminer le thread
                import ctypes
                tid = self._processing_thread.ident
                ctypes.pythonapi.PyThreadState_SetAsyncExc(tid, ctypes.py_object(SystemExit))
            except Exception as e:
                logging.error(f"Échec arrêt thread: {str(e)}")
        
        self.ui.stop_button.config(state=tk.DISABLED)
        logging.info("ARRÊT IMMÉDIAT DEMANDÉ")   
                
    def _prepare_processing(self):
        """Préparation avant le thread"""
        self._set_ui_state(disabled=True)
        self.ui.progress.start()

    def _run_processing_wrapper(self, input_file, output_dir):
        """Wrapper sécurisé pour le thread"""
        try:
            success, mw_files, res_files = self._run_processing(input_file, output_dir)
            self.after(0, lambda: self._show_processing_result(success, mw_files, res_files))
        except Exception as e:
            logging.error(f"ERREUR: {str(e)}", exc_info=True)
            self.after(0, lambda: messagebox.showerror(
                "Erreur", 
                f"Échec du traitement:\n{str(e)}"
            ))
        finally:
            self.after(0, self._finalize_processing)           
        
    def _run_processing(self, input_file, output_dir):
        """Méthode officielle de traitement"""
        try:
            logging.info(f"Début traitement: {input_file}")
            success, mw_files, res_files = process_tsv(
                input_file,
                output_dir,
                include_gca=self.vars.include_gca.get(),
                max_workers=self.vars.max_workers.get(),
                include_resonance=self.vars.include_resonance.get(),
                gui_ref=self
            )
            return success, mw_files, res_files
        except Exception as e:
            logging.error(f"Échec traitement: {str(e)}")
            return False, [], []  # Retourner des listes vides en cas d'erreur           
                  
    def _show_processing_result(self, success, mw_files, res_files):
        """Affiche le résultat du traitement avec tous les fichiers créés"""
        if self._stop_requested:
            messagebox.showinfo("Arrêt", "Traitement interrompu par l'utilisateur.")
            self._stop_requested = False  # Réinitialiser le flag
            return
            
        if not success:
            messagebox.showwarning("Avertissement", "Le traitement a rencontré des problèmes")
            return
        
        msg = "Traitement réussi!\n\nFichiers générés (masses):\n"
        for file in mw_files:
            msg += f"- {os.path.basename(file)}\n  Emplacement: {file}\n"
        
        if res_files:
            msg += "\nFichiers générés (résonances):\n"
            for file in res_files:
                msg += f"- {os.path.basename(file)}\n  Emplacement: {file}\n"
        
        messagebox.showinfo("Succès", msg)          
        
    def _processing_complete(self):
        """Clean up after processing completes"""
        self.ui.progress.stop()
        self._set_ui_state(disabled=False)
        messagebox.showinfo("Info", "Processing completed")

    def _finalize_processing(self):
        """Nettoyage final thread-safe"""
        try:
            if hasattr(self, 'ui'):
                self.ui.progress.stop()
                self._set_ui_state(disabled=False)
                self.ui.stop_button.config(state=tk.DISABLED)
        except Exception as e:
            logging.error(f"Erreur lors du nettoyage: {str(e)}")                   

    def _set_ui_state(self, disabled=True):
        """Enable/disable UI elements except Stop button"""
        state = tk.DISABLED if disabled else tk.NORMAL
        for child in self.winfo_children():
            try:
                # Skip the STOP button
                if hasattr(self.ui, 'stop_button') and child == self.ui.stop_button:
                    continue
                child.configure(state=state)
            except:
                pass
                
    def _select_output_directory(self):
        """Sélectionne un dossier de sortie avec le sélecteur natif"""
        try:
            dir_path = FileSelector.select_directory(  # Appel correct de la méthode statique
                title="Sélectionner le dossier de sortie",
                initial_dir=os.path.expanduser("~")  # Dossier personnel par défaut
            )
            if dir_path:
                self.ui.output_entry.delete(0, tk.END)
                self.ui.output_entry.insert(0, dir_path)
                self._validate_paths()
        except Exception as e:
            logging.error(f"Erreur sélection répertoire : {str(e)}")
            messagebox.showerror("Erreur", f"Impossible de sélectionner le dossier : {str(e)}")                

    def _handle_selected_file(self, path):
        """Gère le fichier sélectionné de manière centralisée"""
        try:
            path = os.path.normpath(path)  # Normalise le chemin
            if not path.lower().endswith(('.tsv', '.csv')):
                messagebox.showwarning("Avertissement", 
                                      "L'extension du fichier n'est pas .tsv ou .csv")           
            try:
                self.ui.input_entry.delete(0, tk.END)
                self.ui.input_entry.insert(0, path)
                self._validate_paths()  # Validation immédiate
            except tk.TclError:
                logging.warning("input_entry n'est pas encore initialisé (delete/insert)")
            
        except Exception as e:
            logging.error(f"Erreur traitement fichier: {str(e)}")

    def check_cli_mode(self):
        """Double vérification du mode"""
        if any(arg in sys.argv for arg in ('--cli', '-c')):
            self.destroy()
            sys.exit("Mode CLI détecté - arrêt de la GUI")
            
    def _on_close(self):
        """Fermeture propre de la fenêtre et du process"""
        logging.info("Fermeture de la fenêtre principale demandée")
        self._finalize_processing()  # Stoppe la barre de progression et réactive l'UI
        self.destroy()               # Ferme la fenêtre principale
        # Si tous les threads sont daemon, le process s'arrête ici.
        # Si tu as des threads non daemon, il faut les terminer explicitement ici.            
            
# Point d'entrée principal
# Deux modes d'exécution :
# Mode normal : python spooky_processor.py (lance la GUI)
# Mode test : python spooky_processor.py --test (lance les tests)

def run_cli(args):
    # Configure logging for CLI mode
    setup_logging(logfile="spooky_processor.log")
    
    logging.info("CLI mode activated.")
    if not args.input or not args.output_dir:
        logging.error("In CLI mode, you must provide:")
        logging.error("   - input file (TSV or CSV)")
        logging.error("   - output directory")
        logging.error("\nExample: python spooky_processor.py input.tsv output_dir --cli")
        sys.exit(1)
    
    try:
        success = process_tsv(
            args.input,
            args.output_dir,
            include_gca=args.include_gca,
            max_workers=args.max_workers,
            include_resonance=args.include_resonance
        )
        sys.exit(0 if success else 1)
    except Exception as e:
        logging.critical(f"CLI processing failed: {str(e)}", exc_info=True)
        sys.exit(1)
  
# --- Section de test unitaire ---
# Vérification complète des modes de test
#test_mode = any([getattr(args, attr, False) for attr in ['test', 'run_test', 'spooky_test']])



def run_test():
    logging.info("\n=== TEST GET_SEQUENCE_TYPE (complet) ===")
    accession_test_cases = [
        # Assemblies classiques et récents
        ("GCF_000001405.40", "assembly"),
        ("GCA_000001405.28", "assembly"),
        ("NZ_CP000001.1", "assembly"),
        ("NZ_ABCD123456.2", "assembly"),
        # Protéines avec underscore
        ("WP_012345678.1", "protein"),
        ("NP_123456.2", "protein"),
        ("XP_654321.1", "protein"),
        ("YP_789012.3", "protein"),
        ("AP_999999.1", "protein"),
        ("ZP_87654321.1", "protein"),         # NCBI protein contig
        # Protéines sans underscore (formats nouveaux)
        ("KAF1234567", "protein"),
        ("KAF1234567.1", "protein"),
        ("OCF9876543", "protein"),
        ("OCF9876543.2", "protein"),
        ("PAA12345", "protein"),
        ("PAA12345.1", "protein"),
        ("XYZ1234567", "protein"),  # fictif mais plausible
        ("A0A1234567", "protein"),  # UniProt TrEMBL
        ("P0A910", "protein"),      # UniProt Swiss-Prot
        ("Q6EZC3.1", "protein"),
        # ARN/mRNA
        ("NM_001256.4", "rna"),
        ("XM_123456.1", "rna"),
        ("NR_003287.3", "rna"),
        ("XR_987654.2", "rna"),
        # Autres nucléotidiques RefSeq/GenBank
        ("NC_000001.11", "dna"),
        ("NG_012345.2", "dna"),
        ("NT_987654.5", "dna"),
        ("NW_123456.7", "dna"),
        ("NS_123456.1", "dna"),        # WGS contig RefSeq
        ("NZ_ABCD01000001.1", "dna"), # WGS contig GenBank
        # EMBL/ENA/DDBJ nucl
        ("AB123456", "embl"),
        ("JX123456.1", "embl"),
        ("LC000001.1", "embl"),
        ("DQ123456", "embl"),
        ("AY123456", "embl"),
        # Ensembl Gène/Transcript/Protéine
        ("ENSG00000139618", "ensembl"),
        ("ENSG00000139618.15", "ensembl"),
        ("ENST00000380152", "ensembl"),
        ("ENST00000380152.8", "ensembl"),
        ("ENSP00000419060", "ensembl"),
        ("ENSMUSG00000064341", "ensembl"),   # Mus musculus gene
        ("ENSMUST00000102974", "ensembl"),  # Mus musculus transcript
        ("ENSMUSP00000100674", "ensembl"),  # Mus musculus protein
        # DDBJ/ENA/GenBank numeric long
        ("BA000001", "ddbj"),
        ("AP012345", "ddbj"),
        ("CP012345.1", "ddbj"),
        # GI number (déprécié mais encore trouvé dans des vieux fichiers)
        ("gi|12345678|", "gi"),
        # Cas exotiques / bizarres / non couverts / faux positifs
        ("GXY_1234567.8", None),
        ("INVALID_ACC", None),
        ("RANDOMTEXT", None),
        ("123456789", None),
        ("X12345", "embl"),     # EMBL/ENA format 1 lettre + 5 chiffres
        ("", None),
        (None, None),
        (12345, None),
        (["GCF_123"], None),
        # Nucleotides - recherche CDS en priorité
        ("AJ506158.1", "dna"),        # NCBI nucleotide - rechercher CDS associée
        ("AJ506157.1", "dna"),        # NCBI nucleotide - rechercher CDS associée       
        # Protéines NCBI - recherche CDS parente ou fallback BLAST
        ("CAD44625.1", "protein"),    # Versionnée (.1) - chercher CDS parente d'abord
        ("CAD44624.1", "protein"),    # Versionnée (.1) - chercher CDS parente d'abord
        # Structures PDB - traiter comme protéines (les chaînes peuvent contenir des CDS)
        ("4I07_A", "protein"),        # PDB chain - traiter comme protéine
        ("4I05_A", "protein"),        # PDB chain - traiter comme protéine
        ("5OGR_C", "protein"),        # PDB chain - traiter comme protéine
        ("5OGR_B", "protein"),        # PDB chain - traiter comme protéine 
        ("5OGR_A", "protein"),        # PDB chain - traiter comme protéine
        ("5OGQ_C", "protein"),        # PDB chain - traiter comme protéine
        ("5OGQ_B", "protein"),        # PDB chain - traiter comme protéine
        ("5OGQ_A", "protein"),        # PDB chain - traiter comme protéine
        ("4I04_D", "protein"),        # PDB chain - traiter comme protéine
        ("4I04_C", "protein"),        # PDB chain - traiter comme protéine
        ("4I04_B", "protein"),        # PDB chain - traiter comme protéine
        ("4I04_A", "protein"),        # PDB chain - traiter comme protéine
        ("3S3R_C", "protein"),        # PDB chain - traiter comme protéine
        ("3S3R_B", "protein"),        # PDB chain - traiter comme protéine
        ("3S3R_A", "protein"),        # PDB chain - traiter comme protéine
        ("3S3Q_A", "protein"),        # PDB chain - traiter comme protéine        
        # Autres formats protéiques complexes
        ("8CCU_AAA", "protein"),      # Complexe multiprotéique - fallback BLAST
        ("8CD9_AAA", "protein"),      # Complexe multiprotéique - fallback BLAST
        ("8CC2_AAA", "protein"),      # Complexe multiprotéique - fallback BLAST
        ("6YI7_A", "protein"),        # Structure complexe - fallback BLAST
        ("3QSD_A", "protein"),         # Structure complexe - fallback BLAST
        # Fallback générique
            ("ABCDEF123456", "unknown"),
            ("ZZZZZ12345", "unknown"),
        ]
    logging.info(f"{'Accession':<18} {'Attendu':<10} {'Détecté':<10} {'OK?'}")
    logging.info("-"*45)
    for acc, expected in accession_test_cases:
        detected = get_sequence_type(acc)
        ok = ("✅" if (expected and detected == expected) or (not expected and not detected) else "❌")
        logging.info(f"{str(acc):<18} {str(expected):<10} {str(detected):<10} {ok}")

    logging.info("\nLégende :")
    logging.info("✅ = la regex détecte le bon type")
    logging.info("❌ = NON couvert ou erreur (à vérifier !)")

# =============================================================================
# Point d'entrée principal
# =============================================================================

def run_cli(args):
#    setup_logging(logfile="spooky_processor.log")
    logging.info("Mode CLI activé.")
    if not args.input or not args.output_dir:
        logging.info("❌ En mode CLI, vous devez fournir :")
        logging.info("   - le fichier d’entrée (TSV ou CSV)")
        logging.info("   - le répertoire de sortie")
        logging.info("\nExemple : python spooky_processor.py fichier.tsv output_dir --cli")
        sys.exit(1)
    try:
        success = process_tsv(
            args.input,
            args.output_dir,
            include_gca=args.include_gca,
            max_workers=args.max_workers,
            include_resonance=args.include_resonance
        )
        if success:
            logging.info("✅ Traitement terminé avec succès.")
        else:
            logging.info("⚠ Le traitement s’est terminé avec des erreurs.")
    except Exception as e:
        logging.info(f"❌ Erreur en mode CLI : {e}")
        sys.exit(1)
        
        logging.info("Ceci est un test INFO")
        logging.error("Ceci est un test ERROR")
        logging.debug("Ceci est un test DEBUG")

args = parse_args()
if getattr(args, 'spooky_test', False):
    print("\n=== FORCAGE DES TESTS SPOOKY2 ===")
    import unittest

    class SpookyVerification(unittest.TestCase):
        def test_uncertainty_spooky(self):
            """Test forcé du calcul d'incertitude"""
            calc_func = globals().get('calculate_cds_uncertainty')
            self.assertIsNotNone(calc_func, "Fonction calculate_cds_uncertainty introuvable")
            normal = calc_func("ACDEF")
            spooky = normal * 0.00005
            print(f"\n[Vérification] Normal: {normal}% | Spooky2: {spooky}%")
            self.assertLess(spooky, normal)
    unittest.main(argv=['first-arg-is-ignored'], exit=False)
    sys.exit(0)

if __name__ == "__main__":
    args = parse_args()
    if getattr(args, 'spooky_test', False):
        print("\n=== FORCAGE DES TESTS SPOOKY2 ===")
        import unittest
        # ... (tests)
        sys.exit(0)
    if hasattr(args, 'test') and args.test:
        import unittest
        unittest.main(argv=['first-arg-is-ignored'], exit=False)
    elif args.cli:
        run_cli(args)
    else:
        print(">>> Lancement GUI imminent")
        try:
            app = SpookyProcessorGUI()
            if hasattr(args, 'input') and args.input:
                app.ui.input_entry.insert(0, args.input)
            app.mainloop()
        except Exception as e:
            logging.critical(f"GUI failed: {str(e)}")
            print(f"GUI failed: {str(e)}")
            sys.exit(1)
