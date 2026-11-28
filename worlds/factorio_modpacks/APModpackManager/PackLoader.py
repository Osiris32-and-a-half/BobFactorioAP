import logging
from pathlib import Path
from typing import TypeVar
from zipfile import ZipFile, Path as ZipPath

from . import BaseModpack

logger = logging.getLogger(f"APModpackManager - factorio with modpacks: PackLoader")

U = TypeVar('U', bound=BaseModpack)
modpacks: dict[str, U] = {}
"""
all the initializes modpacks
"""
def init_modpacks(modpackType: type[U]) -> None:
    """
    This initializes all mod packs it can find
    it checks all locations found in modpack_directories

    This should be run after modpackType is set by the apworld
    """
    modpack_directories = modpackType.modpack_directories
    logger.debug("Initializing modpack manager")

    def load_modpack(modpack_path: Path | ZipPath, filesystems: list[ZipFile]) -> U | None:
        try:
            modpack = modpackType(modpack_path, filesystems=filesystems)
            if modpack.packName in modpacks:
                logger.warning(
                    "Skipping modpack at %s: modpack name %r is already initialized",
                    modpack_path,
                    modpack.packName,
                )
                return None
            return modpack
        except Exception as e:
            logger.warning("Skipping modpack that failed to load from %s: %s", modpack_path, e)
            return None

    for directory, filesystems in modpack_directories:
        logger.debug(f"Looking for modpacks in {directory}")
        for modpack_header in directory.glob("*/header.json"):
            modpackPath: Path = modpack_header.parent
            logger.debug(f"Found modpack in: {modpackPath}")
            modpack = load_modpack(modpackPath, filesystems)
            if modpack is not None:
                modpacks[modpack.packName] = modpack
        for zip_path in directory.glob("*.zip"):
            try:
                zip_filesystem = ZipFile(zip_path)
            except Exception as e:
                logger.warning("Skipping modpack archive that failed to open: %s: %s", zip_path, e)
                continue
            filesystems_copy = filesystems.copy()
            filesystems_copy.append(zip_filesystem)
            root = ZipPath(zip_filesystem)
            if not (root / "header.json").exists():
                zip_filesystem.close()
                continue
            logger.debug(f"Found zip modpack in: {zip_path.resolve()}")
            modpack = load_modpack(root, filesystems_copy)
            if modpack is None:
                zip_filesystem.close()
                continue
            modpacks[modpack.packName] = modpack
