from pathlib import Path

page_path = Path(r"D:\CLIP\app\page.tsx")
code = page_path.read_text(encoding="utf-8")

old_brand = '''          <span className="brand-copy">
            <strong>Clipforge</strong>
            <span>Video Workspace</span>
          </span>'''

new_brand = '''          <span className="brand-copy">
            <strong>Clipforge</strong>
            <span>Video Workspace</span>
            <small style={{ fontSize: 10.5, fontWeight: 600, color: 'var(--ink-secondary)', marginTop: 1 }}>
              By W.Jek
            </small>
          </span>'''

assert old_brand in code, "Bagian brand-copy tidak ditemukan."
page_path.write_text(code.replace(old_brand, new_brand, 1), encoding="utf-8")
print("Label 'By W.Jek' berhasil ditambahkan!")
