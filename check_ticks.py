import os

for root, dirs, files in os.walk('.'):
    for file in files:
        if file.endswith('.py'):
            path = os.path.join(root, file)
            try:
                with open(path, 'r') as f:
                    lines = f.readlines()
                    for i, line in enumerate(lines):
                        if 'mt5.symbol_info_tick(symbol)' in line:
                            print(f"--- {path} line {i+1} ---")
                            for k in range(i, min(i+5, len(lines))):
                                print(f"{k+1}: {lines[k].strip()}")
            except:
                pass
