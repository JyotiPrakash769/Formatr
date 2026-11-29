"""FORMATR command line (also used by the Explorer right-click menu).

    FORMATR.exe convert --to jpg photo.heic other.heic [--out DIR]
    FORMATR.exe preset whatsapp-video clip.mp4
    FORMATR.exe run pdf-merge a.pdf b.pdf --param name=joined
    FORMATR.exe formats file.epub
    FORMATR.exe presets
Add --notify to show a Windows notification when done (the right-click menu does this).
"""
import argparse
import ctypes
import os
import sys

COMMANDS = {"convert", "preset", "run", "formats", "presets", "help", "--help", "-h"}


def _attach_console():
    """FORMATR.exe is a windowed app; borrow the terminal it was started from for output."""
    if sys.platform == "win32" and ctypes.windll.kernel32.AttachConsole(-1):  # ATTACH_PARENT_PROCESS
        sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        sys.stderr = sys.stdout
    elif sys.stdout is None:
        sys.stdout = sys.stderr = open(os.devnull, "w")


def main(argv: list[str]) -> int:
    _attach_console()
    parser = argparse.ArgumentParser(prog="FORMATR", description="Convert files on this PC. Results go to your FORMATR output folder.")
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("convert", help="convert files to a format")
    p.add_argument("--to", required=True, help="target format, e.g. jpg, pdf, mp3, docx")
    p.add_argument("files", nargs="+")
    p = sub.add_parser("preset", help="run a preset (see: FORMATR presets)")
    p.add_argument("name")
    p.add_argument("files", nargs="+")
    p = sub.add_parser("run", help="run any tool by id with --param key=value")
    p.add_argument("op")
    p.add_argument("files", nargs="+")
    p.add_argument("--param", action="append", default=[], help="tool setting, e.g. --param target_mb=16")
    p = sub.add_parser("formats", help="list what a file can be converted to")
    p.add_argument("file")
    sub.add_parser("presets", help="list presets")
    for sp in sub.choices.values():
        sp.add_argument("--out", help="output folder (default: your FORMATR output folder)")
        sp.add_argument("--notify", action="store_true", help="show a Windows notification when done")
    args = parser.parse_args([a for a in argv if a not in ("help",)] or ["--help"])

    from backend import graph, ops, presets
    from backend.detect import detect_file

    if args.cmd == "presets":
        for pr in presets.all_presets():
            print(f"  {pr['id']:<18} {pr['name']}")
        return 0
    if args.cmd == "formats":
        fmt = detect_file(args.file)
        print(f"{os.path.basename(args.file)} is {fmt.upper()}. It can become:")
        for g in graph.targets_for(fmt):
            print(f"  {g['group']}: " + ", ".join(t["format"] for t in g["targets"]))
        return 0

    if args.cmd == "convert":
        op_id, params = "convert", {"target": args.to.lower().lstrip(".")}
    elif args.cmd == "preset":
        pr = presets.get(args.name)
        if not pr:
            print(f"Unknown preset “{args.name}”. Run: FORMATR presets")
            return 2
        op_id, params = pr["op"], dict(pr.get("params", {}))
    else:
        op_id = args.op
        params = dict(kv.split("=", 1) for kv in args.param if "=" in kv)

    files = [os.path.abspath(f) for f in args.files]
    missing = [f for f in files if not os.path.isfile(f)]
    if missing:
        print("File not found: " + ", ".join(missing))
        return 2

    groups = [files] if ops.REGISTRY.get(op_id) and ops.REGISTRY[op_id].multi else [[f] for f in files]
    outputs, errors = [], []
    for group in groups:
        try:
            result = ops.run_op(op_id, [(f, os.path.basename(f)) for f in group], params,
                                out_dir=os.path.abspath(args.out) if args.out else None, source="cli")
            for o in result["outputs"]:
                print(f"OK      {os.path.basename(group[0])} -> {o}")
            outputs += result["outputs"]
            if result["data"] is not None:
                print(result["data"])
        except Exception as e:
            print(f"FAILED  {os.path.basename(group[0])}: {e}")
            errors.append((group[0], str(e)))

    if args.notify:
        from backend import desktop
        bundle = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        desktop.register_aumid(os.path.join(bundle, "frontend", "logo.png"))
        title = ops.REGISTRY[op_id].title if op_id in ops.REGISTRY else "FORMATR"
        if errors and not outputs:
            desktop.notify(f"{title} failed", errors[0][1][:200])
        else:
            body = f"Saved {os.path.basename(outputs[0])}" if len(outputs) == 1 else f"{len(outputs)} files saved"
            if errors:
                body += f" · {len(errors)} failed"
            desktop.notify(title, body, folder=os.path.dirname(outputs[0]) if outputs else None,
                           file_path=outputs[0] if len(outputs) == 1 else None)
    return 1 if errors else 0
