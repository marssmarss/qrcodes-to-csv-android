[app]

title = QR Codes to CSV
package.name = qrcodestocsv
package.domain = org.marssmarss

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas

version = 1.0

# Dépendances natives compilées par python-for-android (32b & 64b)
requirements = python3,kivy==2.3.0,pillow,libzbar,pyzbar,pyjnius,android

# Rotation libre Portrait / Paysage (Tablette et Smartphone)
orientation = all

fullscreen = 0

# Icône (optionnelle, placer icon.png 512x512 à la racine)
#icon.filename = %(source.dir)s/icon.png

# Permissions Android (Caméra + Stockage Android 7 à 15)
android.permissions = CAMERA,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,MANAGE_EXTERNAL_STORAGE

android.api = 35
android.minapi = 24
android.ndk = 25b
android.sdk_path = /usr/local/lib/android/sdk
android.ndk_path = /usr/local/lib/android/sdk/ndk/25.2.9519653
android.accept_sdk_license = True

# Double architecture : 64 bits (arm64-v8a) ET 32 bits (armeabi-v7a, ex: Galaxy Tab A SM-T510)
android.archs = arm64-v8a, armeabi-v7a

android.allow_backup = True
p4a.branch = release-2024.01.21

[buildozer]
log_level = 2
warn_on_root = 1
