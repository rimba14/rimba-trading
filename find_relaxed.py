import os
import re

pattern = re.compile(r"tick = mt5\.symbol_info_tick\(symbol\).*?# if is_crypto:.*?time\.sleep\(0\.5\)", re.DOTALL)

for root, dirs, files in os.walk('.'):
    for file in files:
        if file.endswith('.py'):
            path = os.path.join(root, file)
            try:
                with open(path, 'r') as f:
                    content = f.read()
                    if pattern.search(content):
                        print(f"FOUND in {path}")
            except:
                pass
