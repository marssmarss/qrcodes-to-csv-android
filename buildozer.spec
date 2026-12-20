[app]

title = QR Codes to CSV
package.name = qrcodestocsv
package.domain = org.marssmarss

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas

version = 1.0

requirements = python3,kivy==2.3.0,pillow,libzbar,pyzbar,pyjnius,android

# Rotation libre Portrait / Paysage
orientation = all
fullscreen = 0

# Permissions Android (Caméra + Stockage Android 7 à 15)
android.permissions = CAMERA,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE

android.api = 35
android.minapi = 24
android.ndk = 25b
android.sdk_path = /usr/local/lib/android/sdk
android.ndk_path = /usr/local/lib/android/sdk/ndk/25.2.9519653
android.accept_sdk_license = True

# Remplacé dynamiquement par le workflow pour chaque job (32b et 64b)
android.archs = arm64-v8a

android.allow_backup = True
p4a.branch = release-2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
