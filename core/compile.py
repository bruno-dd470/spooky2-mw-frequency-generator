import os
import PyInstaller.__main__

PyInstaller.__main__.run([
    'spooky_gui.py',
    '--onefile',
    '--windowed',
    '--add-data', 'spooky_processor.py:.',
    '--add-data', 'README.txt:.',
    '--add-data', 'ncbi_config.json:.',
    '--additional-hooks-dir', 'hooks',
    '--name', 'SpookyProcessor',
    '--icon', 'app.ico'
])
