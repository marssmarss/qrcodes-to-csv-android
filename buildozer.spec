[app]

title = QR Codes to CSV
package.name = qrcodestocsv
package.domain = org.marssmarss

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas

version = 1.0

requirements = python3,kivy==2.3.0,pillow,libzbar,pyzbar,pyjnius,android

orientation = all
fullscreen = 0

# Icône active (si icon.png n'existe pas dans le dépôt, le workflow en génère une automatiquement)
icon.filename = %(source.dir)s/icon.png

android.permissions = CAMERA,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE

android.api = 35
android.minapi = 24
android.ndk = 25b
android.sdk_path = /usr/local/lib/android/sdk
android.ndk_path = /usr/local/lib/android/sdk/ndk/25.2.9519653
android.accept_sdk_license = True

android.archs = arm64-v8a

android.allow_backup = True
p4a.branch = release-2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
