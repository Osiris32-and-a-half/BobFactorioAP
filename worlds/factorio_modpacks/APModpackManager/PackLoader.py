import logging
from pathlib import Path
from zipfile import is_zipfile, ZipFile, Path as ZipPath

from . import BaseModpack

logger = logging.getLogger(f"APModpackManager - factorio with modpacks: PackLoader")

type AnyPath = Path | ZipPath
modpacks: dict[str, BaseModpack] = {}

def is_zip(item: AnyPath) -> bool:
    if not item.is_file():
        return False
    with item.open("rb") as f:
        return is_zipfile(f)

"""
all the initializes modpacks
"""
def init_modpacks[U: BaseModpack](modpackType: type[U]) -> None:
    """
    This initializes all mod packs it can find
    it checks all locations found in modpack_directories

    This should be run after modpackType is set by the apworld
    """
    modpack_directories = modpackType.modpack_directories
    logger.debug("Initializing modpack manager")

    def load_modpack(modpack_path: AnyPath, filesystems: list[ZipFile]) -> U | None:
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
        for item in directory.iterdir():
            if item.is_dir():
                modpack_header = item / "header.json"
                if modpack_header.is_file():
                    logger.debug(f"Found modpack in: {item}")
                    modpack = load_modpack(item, filesystems)
                    if modpack is not None:
                        modpacks[modpack.packName] = modpack
            elif is_zip(item):
                try:
                    zip_filesystem = ZipFile(item.open("rb"))
                except Exception as e:
                    logger.warning("Skipping modpack archive that failed to open: %s: %s", item, e)
                    continue
                filesystems_copy = filesystems.copy()
                filesystems_copy.append(zip_filesystem)
                root = ZipPath(zip_filesystem)
                if not (root / "header.json").exists():
                    zip_filesystem.close()
                    continue
                logger.debug(f"Found zip modpack in: {item}")
                modpack = load_modpack(root, filesystems_copy)
                if modpack is None:
                    zip_filesystem.close()
                    continue
                modpacks[modpack.packName] = modpack
