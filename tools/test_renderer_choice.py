"""Verify restart-only Debug selection without touching player settings."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import settings


def check(path, expected, choice):
    settings.PATH = path
    import renderer_v2
    import present
    import menu
    import optmenu

    assert renderer_v2.ACTIVE == expected
    assert ("#define SK242_V2" in present.FILMIC_FN) == (expected == "V2")
    cfg = settings.Settings()
    for playing in (False, True):
        rows = menu._rows(playing, settings_only=not playing, cfg_now=cfg)
        row, = [r for t, r in rows if t == 6 and r.key == "renderer"]
        assert row.key in optmenu._RESTART_KEYS and expected in row.note
        assert row.kind == "choice" and row.options == ["V1", "V2"]
        diagnostics = [r for t,r in rows if t==6 and r.key=="render_view"]
        assert bool(diagnostics)==(expected=="V2")
        if diagnostics:
            assert diagnostics[0].options==settings.RENDER_VIEWS
            cfg["render_view"]=7
    cfg[row.key] = row.options.index(choice)
    cfg.save()
    assert settings.Settings()["render_view"]==0
    assert optmenu._text(row, settings.Settings()[row.key]) == choice
    assert renderer_v2.ACTIVE == expected


if __name__ == "__main__":
    if len(sys.argv) > 1:
        check(*sys.argv[1:])
    else:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text('{"show_fps": true}')
            for override, active, save in [("", "V2", "V1"), ("v2", "V2", "V1"),
                                           ("", "V1", "V2"), ("", "V2", "V2")]:
                subprocess.run([sys.executable, __file__, str(path), active, save],
                               env=dict(os.environ, SK242_RENDERER=override), check=True)
            print("PASS renderer default, override and both restart directions")
