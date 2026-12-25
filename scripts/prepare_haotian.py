#!/usr/bin/env python3
"""Prepare Platforms/Xiaomi/haotianPkg inside a fresh 7Night-kqx/uefi-dada tree.

Reuses the verified Xiaomi 15 Pro (haotian / SM8750) board data from
qqraise/haotian-ios26-port (work/ios26-stabilize) and configures the built-in
Project Mu BootManagerMenuApp as an interactive UEFI boot menu.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import uuid
from pathlib import Path

TEXT_EXT = {".c", ".h", ".inf", ".dsc", ".fdf", ".dec", ".inc", ".py", ".asl"}

# DXE dependency opcodes (MdePkg/Include/Pi/PiDependency.h)
EFI_DEP_PUSH = 0x02
EFI_DEP_AND = 0x03
EFI_DEP_END = 0x08

# debug7 fix: inherited UsbConfigDxe.depex requires a GUID with no producer in FV.
USB_CONFIG_DROP_GUID = uuid.UUID("EB97088E-CFDF-49C6-BE4B-D906A5B20E86")
USB_CONFIG_KEEP_GUIDS = (
    uuid.UUID("B0760469-970C-487A-A4B5-28DB7B45CEF1"),
    uuid.UUID("1C34F691-D33D-4E14-B8F8-32C6C029E95B"),
    uuid.UUID("F4E5C7D0-D239-47CB-AACD-7F66EF763238"),
    uuid.UUID("157A5C45-21B2-43C5-BA7C-822FEE5FE599"),
)

# debug9 fix: order UsbfnDwc3Dxe binding behind UsbConfigDxe.
USB_FN_DWC3_APPEND_GUID = uuid.UUID("E722B03F-B250-42CE-8EBD-5BD51812D037")
USB_FN_DWC3_BASE_GUIDS = (
    uuid.UUID("18A031AB-B443-4D1A-A5C0-0C09261E9F71"),
    uuid.UUID("157A5C45-21B2-43C5-BA7C-822FEE5FE599"),
    uuid.UUID("665E3FF6-46CC-11D4-9A38-0090273FC14D"),
    uuid.UUID("26BACCB1-6F42-11D4-BCE7-0080C73C8881"),
    uuid.UUID("26BACCB2-6F42-11D4-BCE7-0080C73C8881"),
    uuid.UUID("1DA97072-BDDC-4B30-99F1-72A0B56FFF2A"),
    uuid.UUID("27CFAC87-46CC-11D4-9A38-0090273FC14D"),
    uuid.UUID("27CFAC88-46CC-11D4-9A38-0090273FC14D"),
    uuid.UUID("B7DFB4E1-052F-449F-87BE-9818FC91B733"),
    uuid.UUID("A46423E3-4617-49F1-B9FF-D1BFA9115839"),
    uuid.UUID("26BACCB3-6F42-11D4-BCE7-0080C73C8881"),
    uuid.UUID("6441F818-6362-4E44-B570-7DBA31DD2453"),
    uuid.UUID("1E5668E2-8481-11D4-BCF1-0080C73C8881"),
    uuid.UUID("665E3FF5-46CC-11D4-9A38-0090273FC14D"),
    uuid.UUID("F4E5C7D0-D239-47CB-AACD-7F66EF763238"),
)

REPL = [
    ("Binaries/dada", "Binaries/haotian"),
    ("dadaPkg", "haotianPkg"),
    ("dada.dsc", "haotian.dsc"),
    ("dada.fdf", "haotian.fdf"),
    ("dada.dec", "haotian.dec"),
    ("sm8750-xiaomi-dada.dtb", "sm8750-xiaomi-haotian.dtb"),
    ("dada-uefi-", "haotian-uefi-"),
    ("dada-imem", "haotian-imem"),
    ("dadaesp", "haotianesp"),
    ("DADA_IMEM_", "HAOTIAN_IMEM_"),
    ('b"DADA    "', 'b"HAOTIAN "'),
    ("Xiaomi 15 (dada)", "Xiaomi 15 Pro (haotian)"),
    ("Xiaomi 15 / dada", "Xiaomi 15 Pro / haotian"),
    ('"dada"', '"haotian"'),
    ("('dada',", "('haotian',"),
    ("PLATFORM_NAME                  = dada", "PLATFORM_NAME                  = haotian"),
    ("dada UEFI trace", "haotian UEFI trace"),
]

DROP_BLOCKS = [
    """  #
  # UniXNU boot manager core (shared by the application and the registrar driver)
  #
  UniXNULib|UniXNUPkg/Library/UniXNULib/UniXNULib.inf

""",
    """  #
  # UniXNU: the menu application, the registrar that makes the platform BDS start it, and the
  # DarwinBoot loader it hands the kernel to.
  #
  UniXNUPkg/Application/UniXNU/UniXNU.inf
  UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf
  DarwinBootPkg/Driver/DarwinBoot.inf

""",
    """  # UniXNU: the registrar publishes the application as the first Boot#### option, the application is
  # the menu, and DarwinBoot is the optional loader for type = "xnu" entries.
  INF UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.inf
  INF UniXNUPkg/Application/UniXNU/UniXNU.inf
  INF DarwinBootPkg/Driver/DarwinBoot.inf

""",
]

OVERRIDES = [
    (
        "haotian.dsc",
        'gSiliciumPkgTokenSpaceGuid.PcdSmbiosSystemModel|"15"',
        'gSiliciumPkgTokenSpaceGuid.PcdSmbiosSystemModel|"15 Pro"',
    ),
    (
        "haotian.dsc",
        'gSiliciumPkgTokenSpaceGuid.PcdSmbiosSystemRetailSku|"24129PN74C"',
        'gSiliciumPkgTokenSpaceGuid.PcdSmbiosSystemRetailSku|"2410DPN6CC"',
    ),
    (
        "haotian.dsc",
        "gSiliciumPkgTokenSpaceGuid.PcdFrameBufferWidth|1200",
        "gSiliciumPkgTokenSpaceGuid.PcdFrameBufferWidth|1440",
    ),
    (
        "haotian.dsc",
        "gSiliciumPkgTokenSpaceGuid.PcdFrameBufferHeight|2670",
        "gSiliciumPkgTokenSpaceGuid.PcdFrameBufferHeight|3200",
    ),
    (
        "haotian.dsc",
        "PLATFORM_GUID                  = 5A3C8E1B-7D2F-4F96-A1E3-9B4C6D8F2A5E",
        "PLATFORM_GUID                  = 5A3C8E1B-7D2F-4F96-A1E3-9B4C6D8F2A5F",
    ),
    (
        "Library/ConfigurationMapLib/ConfigurationMapLib.c",
        '{"EnableLogFsSyncInRetail", 0x1},',
        '{"EnableLogFsSyncInRetail", 0x0},',
    ),
    (
        "Include/APRIORI.inc",
        "  INF Binaries/haotian/QcomPkg/Drivers/DDRInfoDxe/DDRInfoDxe.inf\n",
        "  INF Binaries/haotian/QcomPkg/Drivers/DDRInfoDxe/DDRInfoDxe.inf\n"
        "  INF Binaries/haotian/QcomPkg/Drivers/OcdtDxe/OplusProject.inf\n",
    ),
    (
        "Include/DXE.inc",
        "  INF Binaries/haotian/QcomPkg/Drivers/IPCCDxe/IPCCDxe.inf\n",
        "  INF Binaries/haotian/QcomPkg/Drivers/IPCCDxe/IPCCDxe.inf\n"
        "  INF Binaries/haotian/QcomPkg/Drivers/OcdtDxe/OplusProject.inf\n",
    ),
]


def encode_depex(guids: tuple[uuid.UUID, ...]) -> bytes:
    data = bytearray()
    for guid in guids:
        data.append(EFI_DEP_PUSH)
        data.extend(guid.bytes_le)
    data.extend([EFI_DEP_AND] * (len(guids) - 1))
    data.append(EFI_DEP_END)
    return bytes(data)


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    # Normalize CRLF only for matching? Keep original line endings intact.
    if old not in text:
        if "\r\n" in text:
            old_crlf = old.replace("\n", "\r\n")
            new_crlf = new.replace("\n", "\r\n")
            if old_crlf in text:
                path.write_text(text.replace(old_crlf, new_crlf, 1), encoding="utf-8", errors="surrogateescape")
                return
        raise RuntimeError(f"anchor not found for [{label}] in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", errors="surrogateescape")


def patch_usb_config_depex(path: Path) -> None:
    original = path.read_bytes()
    expected = encode_depex(USB_CONFIG_KEEP_GUIDS + (USB_CONFIG_DROP_GUID,))
    patched = encode_depex(USB_CONFIG_KEEP_GUIDS)
    if original == patched:
        return
    if original != expected:
        raise RuntimeError(f"unexpected UsbConfigDxe depex layout: {path}")
    path.write_bytes(patched)


def patch_usbfn_dwc3_depex(path: Path) -> None:
    original = path.read_bytes()
    base = encode_depex(USB_FN_DWC3_BASE_GUIDS)
    patched = encode_depex(USB_FN_DWC3_BASE_GUIDS + (USB_FN_DWC3_APPEND_GUID,))
    if original == patched:
        return
    if original != base:
        raise RuntimeError(f"unexpected UsbfnDwc3Dxe depex layout: {path}")
    path.write_bytes(patched)


def patch_boot_manager(bm_path: Path, force_menu: bool, menu_on_no_os: bool) -> None:
    if force_menu:
        replace_once(
            bm_path,
            "  // Get Boot Manager Flag\n"
            "  BootManagerFlag = EnterBootManager ();\n"
            "  if (BootManagerFlag == FALSE) {\n"
            "    return;\n"
            "  }\n",
            "  // Always enter BootManagerMenuApp directly on boot for haotian menu testing.\n"
            "  BootManagerFlag = TRUE;\n"
            "  (VOID)EnterBootManager ();\n",
            "force_menu",
        )

    if menu_on_no_os:
        old_unable = (
            "  // Display No Boot OS Logo\n"
            "  Status = DisplayBootGraphic (BG_NO_BOOT_OS);\n"
            "  if (EFI_ERROR (Status)) {\n"
            "    DEBUG ((EFI_D_ERROR, \"%a: Failed to Display No Boot OS Logo! Status = %r\\n\", __FUNCTION__, Status));\n"
            "    Print (L\"No Operating System Found! Please make sure that an OS is Installed.\\n\");\n"
            "  }\n"
            "\n"
            "  // Wait 10s\n"
            "  gBS->Stall (10000000);\n"
            "\n"
            "  // Shutdown\n"
            "  gRT->ResetSystem (EfiResetShutdown, EFI_SUCCESS, 0, NULL);\n"
            "\n"
            "  // Do Cpu Dead Loop\n"
            "  CpuDeadLoop ();\n"
        )
        new_unable = (
            "  // Return to the interactive Boot Manager menu instead of shutting down.\n"
            "  while (TRUE) {\n"
            "    EFI_BOOT_MANAGER_LOAD_OPTION LoadOption;\n"
            "    Status = MsBootOptionsLibGetBootManagerMenu (&LoadOption, NULL);\n"
            "    if (!EFI_ERROR (Status)) {\n"
            "      EfiBootManagerBoot           (&LoadOption);\n"
            "      EfiBootManagerFreeLoadOption (&LoadOption);\n"
            "      gBS->Stall (500000);\n"
            "      continue;\n"
            "    }\n"
            "    Print (L\"No Operating System Found and BootManagerMenuApp failed: %r\\n\", Status);\n"
            "    gBS->Stall (10000000);\n"
            "    gRT->ResetSystem (EfiResetShutdown, EFI_SUCCESS, 0, NULL);\n"
            "    CpuDeadLoop ();\n"
            "  }\n"
        )
        replace_once(bm_path, old_unable, new_unable, "menu_on_no_os")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--uefi-root", type=Path, required=True)
    parser.add_argument("--haotian-ref", type=Path, required=True)
    parser.add_argument("--build-mode", choices=["RELEASE", "DEBUG"], default="RELEASE")
    parser.add_argument("--force-menu", action="store_true")
    parser.add_argument("--menu-on-no-os", action="store_true")
    parser.add_argument("--usb-host-only", action="store_true")
    parser.add_argument("--keep-trace", action="store_true")
    args = parser.parse_args()

    root = args.uefi_root.resolve()
    ref = args.haotian_ref.resolve()
    src = root / "Platforms/Xiaomi/dadaPkg"
    dst = root / "Platforms/Xiaomi/haotianPkg"

    if not src.is_dir():
        raise RuntimeError(f"missing source package: {src}")
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)

    for old, new in (("dada.dsc", "haotian.dsc"), ("dada.fdf", "haotian.fdf"), ("dada.dec", "haotian.dec")):
        p = dst / old
        if p.exists():
            p.rename(dst / new)

    for f in sorted(dst.rglob("*")):
        if not f.is_file() or f.suffix not in TEXT_EXT:
            continue
        orig = text = f.read_text(encoding="utf-8", errors="surrogateescape")
        for a, b in REPL:
            text = text.replace(a, b)
        for blk in DROP_BLOCKS:
            text = text.replace(blk, "")
        if text != orig:
            f.write_text(text, encoding="utf-8", errors="surrogateescape")

    for rel, old, new in OVERRIDES:
        replace_once(dst / rel, old, new, f"{rel}:{old[:32]}")

    # Replace FdtBlob with stock haotian DTB
    fdt_dir = dst / "FdtBlob"
    for f in fdt_dir.glob("*"):
        f.unlink()
    shutil.copy(ref / "haotian.dtb", fdt_dir / "sm8750-xiaomi-haotian.dtb")

    # Replace MemoryMapLib & haotian.dec with haotian verified versions
    shutil.copy(ref / "haotian-port/MemoryMapLib.c", dst / "Library/MemoryMapLib/MemoryMapLib.c")
    shutil.copy(ref / "haotian-port/MemoryMapLib.inf", dst / "Library/MemoryMapLib/MemoryMapLib.inf")
    shutil.copy(ref / "haotian-port/haotian.dec", dst / "haotian.dec")

    # Copy haotian UefiTraceDxe if kept; otherwise remove to save ~44 KiB in FVMAIN
    trace_dst = dst / "Drivers/UefiTraceDxe"
    if args.keep_trace:
        if trace_dst.exists():
            shutil.rmtree(trace_dst)
        shutil.copytree(ref / "haotian-port/UefiTraceDxe", trace_dst)
    else:
        if trace_dst.exists():
            shutil.rmtree(trace_dst)
        replace_once(
            dst / "haotian.dsc",
            "  haotianPkg/Drivers/UefiTraceDxe/UefiTraceDxe.inf\n",
            "",
            "drop UefiTraceDxe from haotian.dsc",
        )
        replace_once(
            dst / "Include/DXE.inc",
            "  INF haotianPkg/Drivers/UefiTraceDxe/UefiTraceDxe.inf\n",
            "",
            "drop UefiTraceDxe from DXE.inc",
        )

    # Optional: disable UsbfnDwc3Dxe when testing USB Host hard-drive boot
    if args.usb_host_only:
        line = "  INF Binaries/haotian/QcomPkg/Drivers/UsbfnDwc3Dxe/UsbfnDwc3Dxe.inf\n"
        replace_once(dst / "Include/APRIORI.inc", line, "", "usb_host_only APRIORI.inc")
        replace_once(dst / "Include/DXE.inc", line, "", "usb_host_only DXE.inc")

    # Stage build config & appended DTB
    (root / "Resources/Configs").mkdir(parents=True, exist_ok=True)
    (root / "Resources/DTBs").mkdir(parents=True, exist_ok=True)
    shutil.copy(ref / "haotian-port/haotian.toml", root / "Resources/Configs/haotian.toml")
    shutil.copy(ref / "haotian.dtb", root / "Resources/DTBs/haotian.dtb")

    # Copy Binaries/dada -> Binaries/haotian and apply verified USB depex fixes
    bdst = root / "Binaries/haotian"
    if bdst.exists():
        shutil.rmtree(bdst)
    shutil.copytree(root / "Binaries/dada", bdst)
    patch_usb_config_depex(bdst / "QcomPkg/Drivers/UsbConfigDxe/UsbConfigDxe.depex")
    if not args.usb_host_only:
        patch_usbfn_dwc3_depex(bdst / "QcomPkg/Drivers/UsbfnDwc3Dxe/UsbfnDwc3Dxe.depex")

    # Patch SiliciumPkg BootManagerLib for interactive menu behavior
    bm_path = root / "Silicon/Silicium/SiliciumPkg/Library/BootManagerLib/BootManager.c"
    patch_boot_manager(bm_path, force_menu=args.force_menu, menu_on_no_os=args.menu_on_no_os)

    # Sanity checks
    dsc = (dst / "haotian.dsc").read_text(encoding="utf-8", errors="surrogateescape")
    fdf = (dst / "haotian.fdf").read_text(encoding="utf-8", errors="surrogateescape")
    assert len(re.findall(r"UniXNU|DarwinBoot", dsc + fdf)) == 0, "leftover UniXNU/DarwinBoot reference"
    assert "PcdFrameBufferWidth|1440" in dsc, "framebuffer width override missing"
    assert "PcdFrameBufferHeight|3200" in dsc, "framebuffer height override missing"
    assert (
        (bdst / "QcomPkg/Drivers/UsbConfigDxe/UsbConfigDxe.depex").read_bytes()
        == encode_depex(USB_CONFIG_KEEP_GUIDS)
    ), "UsbConfigDxe depex mismatch"

    print("OK: haotianPkg prepared cleanly")
    print(f"  build_mode={args.build_mode} force_menu={args.force_menu} menu_on_no_os={args.menu_on_no_os}")
    print(f"  usb_host_only={args.usb_host_only} keep_trace={args.keep_trace}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
