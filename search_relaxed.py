import os

for root, dirs, files in os.walk('.'):
    for file in files:
        if file.endswith('.py'):
            path = os.path.join(root, file)
            try:
                with open(path, 'r') as f:
                    content = f.read()
                    if 'is_crypto' in content and 'sleep' in content:
                        lines = content.splitlines()
                        for i, line in enumerate(lines):
                            if 'is_crypto' in line and '#' in line and 'if' in line:
                                # Look around for sleep
                                start = max(0, i-5)
                                end = min(len(lines), i+6)
                                context = lines[start:end]
                                if any('sleep' in l for l in context):
                                    print(f"MATCH in {path} at line {i+1}")
                                    for j, l in enumerate(context):
                                        print(f"  {start+j+1}: {l}")
            except:
                pass
