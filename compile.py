import os
import sys
import shutil
from pathlib import Path
import PyInstaller.__main__

project_root = os.path.abspath('.')

gui_path = os.path.join(project_root, 'gui', 'spooky_gui.py')
core_path = os.path.join(project_root, 'core', 'spooky_processor.py')
readme_path = os.path.join(project_root, 'README.txt')
config_path = os.path.join(project_root, 'ncbi_config.json')
icon_path = os.path.join(project_root, 'app.ico')
hooks_dir = os.path.join(project_root, 'hooks')

def clean_previous_builds():
    build_path = os.path.join(project_root, "build")
    dist_path = os.path.join(project_root, "dist")
    for path in [build_path, dist_path]:
        if os.path.exists(path):
            print(f"Nettoyage du dossier {path}...")
            try:
                shutil.rmtree(path)
            except Exception as e:
                print(f"Échec du nettoyage : {e}")
                return False
    return True

def build_application():
    pyinstaller_args = [
        gui_path,
        '--onefile',
        '--console',
        '--name', 'SpookyProcessor',
        '--add-data', f'{config_path};.',
        '--add-data', f'{readme_path};.',
        '--add-data', f'{core_path};core',
        '--add-data', f'{os.path.join(project_root, "gui")};gui',
        '--additional-hooks-dir', hooks_dir,
        '--hidden-import', 'Bio.Entrez',
        '--hidden-import', 'tkinter',
        '--noconfirm',
        '--clean',
        '--distpath', os.path.join(project_root, 'dist')
    ]
    # Ajout de l'icône si présente
    if os.path.exists(icon_path):
        pyinstaller_args.extend(['--icon', icon_path])

    try:
        PyInstaller.__main__.run(pyinstaller_args)
        return True
    except Exception as e:
        print(f"Erreur lors de la compilation : {e}")
        return False

if __name__ == '__main__':
    print("=== Début de la compilation ===")

    if not clean_previous_builds():
        print("Impossible de nettoyer les builds précédents")
        sys.exit(1)

    if build_application():
        print("\nCompilation réussie!")
        print(f"L'exécutable se trouve dans : {os.path.join(project_root, 'dist')}")
    else:
        print("\nÉchec de la compilation")

    input("\nAppuyez sur Entrée pour quitter...")