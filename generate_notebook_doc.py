import os

# Configuration
# Use hardcoded path if it exists, otherwise default to current directory for portability
DEFAULT_ROOT = r"C:\Sentinel_Project"
ROOT_DIR = DEFAULT_ROOT if os.path.exists(DEFAULT_ROOT) else os.getcwd()
OUTPUT_FILE = os.path.join(ROOT_DIR, "Adaptive_Sentinel_Source.md")

EXTENSIONS = {'.py', '.json', '.bat', '.toml'}
EXCLUDE_DIRS = {
    'venv', '__pycache__', 'bitmex_archive', 'arctic_db', 'hft_data', 
    'zipline_data', 'backtest', 'SentinelHub', 'programs', '.archon', 
    '.lmstudio', '.ollama', 'Bluestacks', 'Config.Msi', 'Intel', 
    'NASA_POLYMARKET', 'Obsidian', 'PerfLogs', 'Recovery', 'Superwhisper',
    'system_archive', 'found.000', 'found.001', 'boot', 'bin'
}
MAX_JSON_SIZE_KB = 500  # Skip massive JSON data dumps

def get_files_to_process(root_dir):
    """
    Scans the root directory and returns a sorted list of (rel_path, full_path) tuples
    for files matching the extensions and not in excluded directories.
    """
    files_to_process = []
    print(f"[*] Scanning {root_dir}...")
    
    for root, dirs, files in os.walk(root_dir):
        # Filter directories: exclude specific names and hidden folders
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and 'arctic' not in d.lower() and not d.startswith('.')]
        
        for file in files:
            ext = os.path.splitext(file)[1].lower()
            if ext in EXTENSIONS:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, root_dir)
                
                # Special handling for JSON size
                if ext == '.json':
                    if os.path.getsize(full_path) > MAX_JSON_SIZE_KB * 1024:
                        print(f"[!] Skipping large JSON: {rel_path}")
                        continue
                
                files_to_process.append((rel_path, full_path))

    # Sort files for a consistent TOC
    files_to_process.sort()
    return files_to_process

def format_markdown_toc(files_to_process):
    """
    Generates the Table of Contents section for the markdown document.
    """
    toc_lines = ["\n## Table of Contents"]
    for rel_path, _ in files_to_process:
        # Clean path for anchor: remove '.', '/', '\' and lowercase
        anchor = rel_path.replace('.', '').replace('/', '').replace('\\', '').lower()
        toc_lines.append(f"- [{rel_path}](#{anchor})")
    toc_lines.append("\n---\n")
    return toc_lines

def format_file_content(rel_path, full_path):
    """
    Reads a file and returns its content formatted as a markdown block.
    """
    print(f"[*] Processing {rel_path}...")
    lines = []
    lines.append(f"## /{rel_path.replace('\\', '/')}")

    ext = os.path.splitext(rel_path)[1].lower()
    lang = "python" if ext == ".py" else ("json" if ext == ".json" else "bash")
    
    lines.append(f"````{lang}")
    try:
        with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
            lines.append(content)
    except Exception as e:
        lines.append(f"ERROR READING FILE: {e}")

    lines.append("````\n")
    return lines

def generate_notebook_doc():
    """
    Main orchestration function to generate the codebase documentation.
    """
    files_to_process = get_files_to_process(ROOT_DIR)

    markdown_content = ["# Adaptive Sentinel Source Codebase"]
    markdown_content.extend(format_markdown_toc(files_to_process))

    for rel_path, full_path in files_to_process:
        markdown_content.extend(format_file_content(rel_path, full_path))

    print(f"[*] Writing to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        f.write("\n".join(markdown_content))
    
    print("[SUCCESS] NotebookLM ingestion document generated.")

if __name__ == "__main__":
    generate_notebook_doc()
