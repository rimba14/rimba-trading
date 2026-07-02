import os
import re

for root, dirs, files in os.walk('.'):
    for file in files:
        if file.endswith('.py'):
            path = os.path.join(root, file)
            try:
                with open(path, 'r') as f:
                    content = f.read()
                    if 'mt5.symbol_info_tick(symbol)' in content and 'is_crypto' in content:
                        print(f"Possible match in {path}")
                        lines = content.splitlines()
                        for i, line in enumerate(lines):
                            if 'mt5.symbol_info_tick(symbol)' in line:
                                print(f"  {i+1}: {line}")
                                for j in range(i+1, min(i+20, len(lines))):
                                    if 'is_crypto' in lines[j]:
                                        print(f"    {j+1}: {lines[j]}")
            except:
                pass
