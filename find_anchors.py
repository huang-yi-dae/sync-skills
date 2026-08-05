from pathlib import Path
t = Path('src/App.tsx').read_text(encoding='utf-8')
markers = ['<ConflictSection', '<section className="section">', '{activeTab === "market"']
for m in markers:
    print(m, t.index(m))
