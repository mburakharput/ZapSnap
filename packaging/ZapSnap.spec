# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

datas = [(str(ROOT / 'assets'), 'assets')]
binaries = []
hiddenimports = ['src.ui.zapsnap_theme', 'src.ui.zapsnap_layout', 'src.ui.zapsnap_columns',
    'src.ui.zapsnap_workspace', 'src.ui.zapsnap_ui_settings',
    'src.channels.channel_view_export', 'src.channels.reference_ordering',
    'src.channels.zapsnap_analysis',
    'src.channels.zapsnap_channel_tools', 'src.channels.zapsnap_legacy_core',
    'src.devices.capability_report', 'src.devices.chmax', 'src.devices.cmdb_analog',
    'src.devices.device_import', 'src.devices.dreamstar_import', 'src.devices.dvbviewer_ini', 'src.devices.grundig_config',
    'src.devices.hisense_servicelist', 'src.devices.lg_binary_tll', 'src.devices.lg_satellite_tll',
    'src.devices.panasonic_svl', 'src.devices.philips_binary', 'src.devices.philips_channelmap',
    'src.devices.philips_legacy_binary', 'src.devices.philips_map30_bundle', 'src.devices.philips_repair_xml',
    'src.devices.samsung_scm', 'src.devices.satcodx', 'src.devices.sony_new',
    'src.devices.toshiba_chmgt', 'src.devices.toshiba_settings',
    'src.devices.zapsnap_philips_readers', 'src.devices.zapsnap_device_readers',
    'src.devices.zapsnap_device_matrix', 'src.devices.zapsnap_device_report',
    'src.devices.zapsnap_schema_probe',
    'src.favorites.zapsnap_favorites', 'src.favorites.zapsnap_merge',
    'src.satellites.catalog', 'src.satellites.diff', 'src.satellites.rf_audit', 'src.satellites.transponders',
    'src.storage.zapsnap_preferences', 'src.storage.zapsnap_data_migration', 'src.storage.zapsnap_file_lock',
    'src.recovery.zapsnap_recovery', 'src.recovery.zapsnap_history', 'src.recovery.zapsnap_unified_history',
    'src.updates.release_updater', 'src.updates.update_config', 'src.updates.update_signature',
    'src.updates.update_ui',
    'scripts.regression.zapsnap_real_fixture_regression', 'scripts.regression.zapsnap_world_catalog_regression']
tmp_ret = collect_all('tkinterdnd2')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    [str(ROOT / 'legacy/zapsnap_app.py')],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ZapSnap',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(ROOT / 'assets/zapsnap.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ZapSnap',
)