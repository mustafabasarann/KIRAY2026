"""
Script to modularize index.html by extracting inline CSS/JS to separate files
"""

def modularize_html():
    with open('src/frontend/index.html', 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # Extract parts
    head_part = ''.join(lines[0:13]).rstrip()  # Lines 1-13 (before <style>)
    body_part = ''.join(lines[3296:3783]).rstrip()  # After </style> before main <script>
    qwebchannel_and_inline = ''.join(lines[5370:5661]).rstrip()  # QWebChannel + inline scripts
    
    # Create new HTML
    new_html = f'''<!DOCTYPE html>
<html lang="tr">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Çelikkubbe Hava Savunma Sistemi</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link
        href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Orbitron:wght@500;600;700&display=swap"
        rel="stylesheet">
    
    <!-- External CSS -->
    <link rel="stylesheet" href="static/styles.css">
</head>

{body_part}

    <!-- External JavaScript -->
    <script src="static/app.js"></script>
    
{qwebchannel_and_inline}
</body>

</html>'''
    
    # Write new HTML
    with open('src/frontend/index.html', 'w', encoding='utf-8') as f:
        f.write(new_html)
    
    print(f'HTML modularized successfully!')
    print(f'Old size: ~208KB → New size: {len(new_html)} bytes')
    print(f'CSS: static/styles.css')
    print(f'JS: static/app.js')

if __name__ == '__main__':
    modularize_html()
