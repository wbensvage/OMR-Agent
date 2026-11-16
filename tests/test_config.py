from pathlib import Path

from omr_agent import config


def test_shared_paths_and_nested_machine_overrides(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPO_ROOT", tmp_path)
    folder = tmp_path / "configs"
    folder.mkdir()
    (folder / "paths.yaml").write_text(
        "data_root: data\nabcm2ps: abcm2ps\n"
        "model_envs:\n  copista: .envs/copista/python.exe\n"
        "  homr: .envs/homr/python.exe\n", encoding="utf-8"
    )
    defaults = config.paths()
    assert defaults["abcm2ps"] == "abcm2ps"
    assert defaults["data_root"] == str((tmp_path / "data").resolve())
    executable = (tmp_path / "tools" / "abcm2ps.exe").as_posix()
    (folder / "paths.local.yaml").write_text(
        f'abcm2ps: "{executable}"\nmodel_envs:\n  copista: .envs/custom/python.exe\n',
        encoding="utf-8",
    )
    actual = config.paths()
    assert actual["abcm2ps"] == str(Path(executable).resolve())
    assert actual["model_envs"]["copista"] == str((tmp_path / ".envs/custom/python.exe").resolve())
    assert actual["model_envs"]["homr"] == defaults["model_envs"]["homr"]
    assert actual["data_root"] == defaults["data_root"]
