from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from typing import Any

from ..APModpackManager.PackLoader import modpacks


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
GENERATION_TIMEOUT_SECONDS = 300
SERVER_START_TIMEOUT_SECONDS = 30
CLIENT_START_TIMEOUT_SECONDS = 180


def _read_log(path: Path) -> str:
    if not path.exists():
        return ""
    with path.open(encoding="utf-8", errors="replace") as log_file:
        return log_file.read()


def _terminate_process_group(process: subprocess.Popen[Any]) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass

    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=10)


def _unused_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _subprocess_environment(**extra: str) -> dict[str, str]:
    environment = os.environ.copy()
    existing_pythonpath = environment.get("PYTHONPATH")
    pythonpath = str(REPOSITORY_ROOT)
    if existing_pythonpath:
        pythonpath += os.pathsep + existing_pythonpath
    environment["PYTHONPATH"] = pythonpath
    environment.update(extra)
    return environment


def _load_mod_info(mod_archive: Path) -> dict[str, Any]:
    with zipfile.ZipFile(mod_archive) as archive:
        info_path = next(
            name for name in archive.namelist() if name.endswith("/info.json")
        )
        return json.loads(archive.read(info_path))


class TestFactorioEndToEnd(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("AP_FACTORIO_E2E") == "1",
        "Set AP_FACTORIO_E2E=1 to run the Factorio end-to-end test.",
    )
    def test_all_modpacks_gen_to_bridge(self) -> None:
        modpacks_str = os.environ.get("FACTORIO_E2E_MODPACKS", "")
        run_modpacks: list[str]
        if not modpacks_str:
            run_modpacks = list(modpacks.keys())
        else:
            run_modpacks = modpacks_str.split(",")
            invalid_packs = [modpack for modpack in run_modpacks if modpack not in modpacks]
            self.assertFalse(
                invalid_packs,
                f"Invalid modpacks in FACTORIO_E2E_MODPACKS: {invalid_packs}",
            )

        for modpack in run_modpacks:
            with self.subTest(modpack=modpack):
                self.generated_seed_connects_to_local_server_and_runs_in_factorio(modpack)



    def generated_seed_connects_to_local_server_and_runs_in_factorio(self, modpack: str) -> None:
        executable_value = os.environ.get("FACTORIO_E2E_EXECUTABLE", "")
        self.assertTrue(
            executable_value,
            "Set FACTORIO_E2E_EXECUTABLE to the Factorio executable.",
        )
        executable = Path(executable_value).expanduser().resolve()
        self.assertTrue(executable.is_file(), f"Factorio executable not found: {executable}")
        self.assertTrue(os.access(executable, os.X_OK), f"Factorio is not executable: {executable}")

        mods_value = os.environ.get("FACTORIO_E2E_MODS_DIR", "")
        self.assertTrue(
            mods_value,
            "Set FACTORIO_E2E_MODS_DIR to the Factorio mods directory.",
        )
        mods_source = (Path(mods_value)/modpack).expanduser().resolve()
        self.assertTrue(mods_source.is_dir(), f"Factorio mods directory not found: {mods_source}")

        with tempfile.TemporaryDirectory(prefix="factorio-ap-e2e-") as temporary_directory:
            temporary_root = Path(temporary_directory)
            generated_output = temporary_root / "generated"
            generated_output.mkdir(parents=True)
            player_files = temporary_root / "players"
            player_files.mkdir(parents=True)
            isolated_user_data = temporary_root / "archipelago-user"
            isolated_user_data.mkdir(parents=True)
            staged_mods = temporary_root / "factorio-mods"
            staged_mods.mkdir(parents=True)
            factorio_user_data = temporary_root / "factorio-user"
            factorio_user_data.mkdir(parents=True)
            generation_work = temporary_root / "generation"
            generation_work.mkdir(parents=True)
            bridge_work = temporary_root / "bridge"
            bridge_work.mkdir(parents=True)
            server_work = temporary_root / "server"
            server_work.mkdir(parents=True)

            generated_archive, multidata_path, generated_mod_path = self._generate_seed(
                player_files,
                generated_output,
                isolated_user_data,
                generation_work,
                modpack
            )
            mod_info = _load_mod_info(generated_mod_path)
            self._assert_factorio_version(executable, mod_info)
            self._stage_mods(mods_source, generated_mod_path, mod_info, staged_mods)

            config_path = temporary_root / "factorio-config.ini"
            config_path.write_text(
                "[path]\n"
                "read-data=__PATH__executable__/../../data\n"
                f"write-data={factorio_user_data}\n",
                encoding="utf-8",
            )
            (bridge_work / "host.yaml").write_text(
                "factorio_modpacks_options:\n"
                f"  executable: {json.dumps(str(executable))}\n",
                encoding="utf-8",
            )

            server_port = _unused_local_port()
            ap_server_log = temporary_root / "ap-server.log"
            bridge_log = temporary_root / "factorio-bridge.log"
            server_command = [
                sys.executable,
                str(REPOSITORY_ROOT / "MultiServer.py"),
                str(multidata_path),
                "--host",
                "127.0.0.1",
                "--port",
                str(server_port),
                "--disable_save",
                "--auto_shutdown",
                "240",
                "--log_network",
            ]

            ap_server_process: subprocess.Popen[Any] | None = None
            bridge_process: subprocess.Popen[Any] | None = None
            with ap_server_log.open("w", encoding="utf-8") as server_output, \
                    bridge_log.open("w", encoding="utf-8") as bridge_output:
                try:
                    ap_server_process = subprocess.Popen(
                        server_command,
                        cwd=server_work,
                        stdout=server_output,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    self._wait_for_server(
                        ap_server_process, server_port, ap_server_log
                    )

                    bridge_process = subprocess.Popen(
                        self._bridge_command(
                            executable,
                            staged_mods,
                            config_path,
                            isolated_user_data,
                            server_port,
                        ),
                        cwd=bridge_work,
                        stdout=bridge_output,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        env=_subprocess_environment(
                            FACTORIO_E2E_EXECUTABLE=str(executable),
                            FACTORIO_E2E_USER_DATA=str(isolated_user_data),
                        ),
                        start_new_session=True,
                    )
                    self._wait_for_bridge(
                        ap_server_process,
                        bridge_process,
                        ap_server_log,
                        bridge_log,
                    )
                finally:
                    if bridge_process is not None:
                        _terminate_process_group(bridge_process)
                    if ap_server_process is not None:
                        _terminate_process_group(ap_server_process)

            self.assertTrue(generated_archive.is_file())
            self.assertIn(f"Loading mod {mod_info['name']} ", _read_log(bridge_log))
            self.assertIn("Factorio initialised", _read_log(bridge_log))
            self.assertIn(
                "Now that you are connected",
                _read_log(ap_server_log),
                "The local Archipelago server did not authenticate the Factorio client.",
            )

    def _generate_seed(
        self,
        player_files: Path,
        output_directory: Path,
        isolated_user_data: Path,
        generation_work: Path,
        modpack: str
    ) -> tuple[Path, Path, Path]:
        (player_files / "FactorioE2E.yaml").write_text(
            "name: FactorioE2E\n"
            "game: Factorio Modpacks\n"
            "Factorio Modpacks:\n"
            "  packname:\n"
           f"    \"{modpack}\": 1\n"
            "  tech_tree_information:\n"
            "    none: 1\n",
            encoding="utf-8",
        )
        generation_script = (
            "import sys\n"
            "import Utils\n"
            "Utils.user_path.cached_path = sys.argv[1]\n"
            "import Generate\n"
            "args, seed = Generate.main(Generate.mystery_argparse(sys.argv[2:]))\n"
            "from Main import main\n"
            "main(args, seed)\n"
        )
        generation_command = [
            sys.executable,
            "-c",
            generation_script,
            str(isolated_user_data),
            "--player_files_path",
            str(player_files),
            "--outputpath",
            str(output_directory),
            "--seed",
            "548921",
            "--multi",
            "1",
            "--spoiler",
            "0",
        ]
        generation_environment = _subprocess_environment()
        result = subprocess.run(
            generation_command,
            cwd=generation_work,
            capture_output=True,
            text=True,
            timeout=GENERATION_TIMEOUT_SECONDS,
            env=generation_environment,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"Archipelago generation failed.\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )

        generated_archives = list(output_directory.glob("AP_*.zip"))
        self.assertEqual(
            len(generated_archives),
            1,
            f"Expected one generated seed archive, found {generated_archives}",
        )
        generated_archive = generated_archives[0]
        with zipfile.ZipFile(generated_archive) as archive:
            multidata_entries = [
                name for name in archive.namelist() if name.endswith(".archipelago")
            ]
            mod_entries = [
                name for name in archive.namelist() if name.lower().endswith(".zip")
            ]
            self.assertEqual(len(multidata_entries), 1)
            self.assertEqual(len(mod_entries), 1)
            multidata_path = output_directory / Path(multidata_entries[0]).name
            multidata_path.write_bytes(archive.read(multidata_entries[0]))
            generated_mod_path = output_directory / Path(mod_entries[0]).name
            generated_mod_path.write_bytes(archive.read(mod_entries[0]))
        return generated_archive, multidata_path, generated_mod_path

    def _assert_factorio_version(
        self, executable: Path, mod_info: dict[str, Any]
    ) -> None:
        version_result = subprocess.run(
            [str(executable), "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        version_match = re.search(r"^Version: (\d+(?:\.\d+)+)", version_result.stdout, re.MULTILINE)
        if version_match is None:
            self.fail(f"Could not parse Factorio version:\n{version_result.stdout}")
        factorio_version = tuple(int(part) for part in version_match.group(1).split("."))
        base_dependency = next(
            (
                dependency
                for dependency in mod_info.get("dependencies", [])
                if dependency.startswith("base >=")
            ),
            None,
        )
        if base_dependency is None:
            self.fail("Generated mod does not declare a base dependency.")
        minimum_match = re.search(r"base >=\s*(\d+(?:\.\d+)+)", base_dependency)
        if minimum_match is None:
            self.fail(f"Unrecognized base dependency: {base_dependency}")
        minimum_version = tuple(int(part) for part in minimum_match.group(1).split("."))
        self.assertGreaterEqual(
            factorio_version,
            minimum_version,
            f"Factorio {'.'.join(map(str, factorio_version))} is older than the generated mod's "
            f"minimum version {'.'.join(map(str, minimum_version))}.",
        )

    def _stage_mods(
        self,
        mods_source: Path,
        generated_mod_path: Path,
        generated_mod_info: dict[str, Any],
        staged_mods: Path,
    ) -> None:
        mod_list_path = mods_source / "mod-list.json"
        self.assertTrue(mod_list_path.is_file(), f"Factorio mod list not found: {mod_list_path}")
        source_mods = json.loads(mod_list_path.read_text(encoding="utf-8"))["mods"]
        installed_mods: dict[str, Path] = {}
        for source_path in mods_source.iterdir():
            if source_path.is_file() and source_path.suffix == ".zip":
                mod_info = _load_mod_info(source_path)
            elif source_path.is_dir() and (source_path / "info.json").is_file():
                mod_info = json.loads((source_path / "info.json").read_text(encoding="utf-8"))
            else:
                continue
            installed_mods[mod_info["name"]] = source_path

        builtin_mods = {"base", "elevated-rails", "quality", "recycler", "space-age"}
        staged_mod_list: list[dict[str, Any]] = []
        for mod in source_mods:
            name = mod["name"]
            if name.startswith("AP-"):
                continue
            staged_mod_list.append({"name": name, "enabled": mod["enabled"]})
            if not mod["enabled"] or name in builtin_mods:
                continue
            source_path = installed_mods.get(name)
            if source_path is None:
                self.fail(f"Enabled mod {name!r} is missing from {mods_source}.")
            target_path = staged_mods / source_path.name
            if source_path.is_dir():
                shutil.copytree(source_path, target_path)
            else:
                shutil.copy2(source_path, target_path)

        shutil.copy2(generated_mod_path, staged_mods / generated_mod_path.name)
        staged_mod_list.append(
            {"name": generated_mod_info["name"], "enabled": True}
        )

        mod_settings_path = mods_source / "mod-settings.dat"
        if mod_settings_path.is_file():
            shutil.copy2(mod_settings_path, staged_mods / mod_settings_path.name)
        (staged_mods / "mod-list.json").write_text(
            json.dumps(
                {
                    "mods": sorted(staged_mod_list, key=lambda mod: mod["name"])
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def _bridge_command(
        self,
        executable: Path,
        staged_mods: Path,
        config_path: Path,
        isolated_user_data: Path,
        server_port: int,
    ) -> list[str]:
        bridge_script = (
            "import os\n"
            "import sys\n"
            "import Utils\n"
            "Utils.user_path.cached_path = os.environ['FACTORIO_E2E_USER_DATA']\n"
            "from worlds.factorio_modpacks import Client\n"
            "Client.gui_enabled = False\n"
            "Client.executable = os.environ['FACTORIO_E2E_EXECUTABLE']\n"
            "Client.launch(*sys.argv[1:])\n"
        )
        return [
            sys.executable,
            "-c",
            bridge_script,
            "--nogui",
            "--connect",
            f"127.0.0.1:{server_port}",
            "--mod-directory",
            str(staged_mods),
            "--config",
            str(config_path),
            "--rcon-port",
            str(_unused_local_port()),
            "--rcon-password",
            "factorio-e2e-rcon",
            "--port",
            str(_unused_local_port()),
        ]

    def _wait_for_server(
        self,
        process: subprocess.Popen[Any],
        port: int,
        log_path: Path,
    ) -> None:
        deadline = time.monotonic() + SERVER_START_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self.fail(
                    f"Local Archipelago server exited with {process.returncode}.\n"
                    f"{_read_log(log_path)}"
                )
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                    return
            except OSError:
                time.sleep(0.1)
        self.fail(f"Local Archipelago server did not start in time.\n{_read_log(log_path)}")

    def _wait_for_bridge(
        self,
        ap_server_process: subprocess.Popen[Any],
        bridge_process: subprocess.Popen[Any],
        ap_server_log: Path,
        bridge_log: Path,
    ) -> None:
        deadline = time.monotonic() + CLIENT_START_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            ap_log_text = _read_log(ap_server_log)
            bridge_log_text = _read_log(bridge_log)
            if (
                "Loading mod AP-" in bridge_log_text
                and "Factorio initialised" in bridge_log_text
                and "Now that you are connected" in ap_log_text
            ):
                return
            if ap_server_process.poll() is not None:
                self.fail(
                    f"Local Archipelago server exited with {ap_server_process.returncode}.\n"
                    f"{ap_log_text}"
                )
            if bridge_process.poll() is not None:
                self.fail(
                    f"Factorio bridge exited with {bridge_process.returncode}.\n"
                    f"{bridge_log_text}\nArchipelago server:\n{ap_log_text}"
                )
            time.sleep(0.25)
        self.fail(
            "Factorio did not connect to the local Archipelago server before the timeout.\n"
            f"Factorio bridge:\n{_read_log(bridge_log)}\n"
            f"Archipelago server:\n{_read_log(ap_server_log)}"
        )
