import ast, os, re, sys, traceback
from pathlib import Path

sys.path.insert(0, r"D:\CLIP\backend")
main_path = Path(r"D:\CLIP\backend\app\main.py")
code = main_path.read_text(encoding="utf-8")

try:
    ast.parse(code)
except SyntaxError as e:
    print(f"[ERROR SYNTAX] Baris {e.lineno}: {e.msg}")
    lines = code.splitlines()
    for idx in range(max(0, (e.lineno or 1) - 5), min(len(lines), (e.lineno or 1) + 5)):
        print(f"{idx+1}: {lines[idx]}")
    sys.exit(1)

export_idx = code.find('"/api/nle/export"')
if export_idx != -1:
    func_start = code.find("def ", export_idx)
    next_route = code.find("\n@app.", func_start + 1)
    func_body = code[func_start:next_route if next_route != -1 else len(code)]

    if "out_path" not in func_body:
        for alt_var in ["output_path", "final_path", "export_path", "result_path", "out_file"]:
            if alt_var in func_body:
                func_body = func_body.replace("out_path", alt_var)
                break

    if "_nle_fallback_find_video(" in code and "_nle_fallback_find_video(" not in func_body:
        m_raise = re.search(
            r'^([ \t]*)if\s+not\s+([a-zA-Z_][a-zA-Z0-9_]*)[^\n]*:\s*\n(?:\1[ \t]+[^\n]*\n){0,3}?\1[ \t]+raise\s+HTTPException',
            func_body,
            re.MULTILINE,
        )
        if m_raise:
            ind, vname = m_raise.group(1), m_raise.group(2)
            patch = (
                f'{ind}if not {vname} or not os.path.exists(str({vname})):\n'
                f'{ind}    {vname} = _nle_fallback_find_video(getattr(req, "video_id", ""), getattr(req, "fallback_url", "") or "")\n'
            )
            func_body = func_body[:m_raise.start()] + patch + func_body[m_raise.start():]

    code = code[:func_start] + func_body + (code[next_route:] if next_route != -1 else "")
    main_path.write_text(code, encoding="utf-8")

try:
    import app.main
    print("[OK] Backend app.main berhasil dimuat tanpa error!")
except Exception:
    print("[ERROR STARTUP BACKEND]:")
    traceback.print_exc()
    sys.exit(1)
