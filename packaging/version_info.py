"""Generate a Windows version resource for PyInstaller."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from PyInstaller.utils.win32.versioninfo import (VSVersionInfo, FixedFileInfo, StringFileInfo,
    StringTable, StringStruct, VarFileInfo, VarStruct)
from sona.runtime import VERSION

number = tuple(map(int, VERSION.split("-")[0].split("."))) + (0,)
resource = VSVersionInfo(
    ffi=FixedFileInfo(filevers=number, prodvers=number, mask=63, flags=0,
                      OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("FileDescription", "Sonaform"),
            StringStruct("OriginalFilename", "Sonaform.exe"),
            StringStruct("ProductName", "Sonaform"),
            StringStruct("ProductVersion", VERSION),
            StringStruct("FileVersion", VERSION),
        ])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)
