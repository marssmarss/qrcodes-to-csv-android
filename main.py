import csv
from datetime import datetime
import json
import math
import os
import struct
import wave

from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.camera import Camera
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

from PIL import Image as PILImage
from pyzbar.pyzbar import decode as zbar_decode

Window.softinput_mode = "pan"


def create_centered_input(**kwargs):
    """Crée un TextInput dont le texte est toujours centré verticalement sur Android."""
    ti = TextInput(multiline=False, **kwargs)

    def _update_padding(instance, *args):
        v_pad = max(4, (instance.height - instance.line_height) / 2.0)
        instance.padding = [14, v_pad, 14, v_pad]

    ti.bind(height=_update_padding, line_height=_update_padding)
    Clock.schedule_once(lambda dt: _update_padding(ti), 0.05)
    return ti


def request_storage_all_files_android11():
    """Ouvre l'écran d'autorisation 'Accès à tous les fichiers' sur Android 11+."""
    if platform != "android":
        return
    try:
        from jnius import autoclass
        BuildVersion = autoclass("android.os.Build$VERSION")
        if BuildVersion.SDK_INT >= 30:
            Environment = autoclass("android.os.Environment")
            if not Environment.isExternalStorageManager():
                Intent = autoclass("android.content.Intent")
                Settings = autoclass("android.provider.Settings")
                Uri = autoclass("android.net.Uri")
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                activity = PythonActivity.mActivity
                intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
                uri = Uri.fromParts("package", activity.getPackageName(), None)
                intent.setData(uri)
                activity.startActivity(intent)
    except Exception as exc:
        print(f"Erreur permission stockage Android 11+: {exc}")


def get_android_camera_labels():
    """Interroge Android pour connaître les caméras réelles (Arrière / Frontale)."""
    if platform != "android":
        return {"Caméra 0": 0, "Caméra 1": 1}
    try:
        from jnius import autoclass
        HardwareCamera = autoclass("android.hardware.Camera")
        CameraInfo = autoclass("android.hardware.Camera$CameraInfo")
        count = HardwareCamera.getNumberOfCameras()
        cam_map = {}
        for i in range(count):
            info = CameraInfo()
            HardwareCamera.getCameraInfo(i, info)
            if info.facing == CameraInfo.CAMERA_FACING_BACK:
                cam_map[f"Caméra Arrière ({i})"] = i
            elif info.facing == CameraInfo.CAMERA_FACING_FRONT:
                cam_map[f"Caméra Frontale ({i})"] = i
            else:
                cam_map[f"Caméra ({i})"] = i
        if cam_map:
            return cam_map
    except Exception as exc:
        print(f"Info caméras Android: {exc}")
    return {"Caméra Arrière (0)": 0, "Caméra Frontale (1)": 1}


def generate_beep_wav(filepath, freq=1000, duration_ms=150):
    if os.path.exists(filepath):
        return
    sample_rate = 22050
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    with wave.open(filepath, "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_samples):
            val = int(16000 * math.sin(2.0 * math.pi * freq * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wav_file.writeframes(frames)


def add_card_background(widget, rgba=(0.08, 0.10, 0.14, 0.85), radius=12):
    with widget.canvas.before:
        Color(*rgba)
        rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])

    def update_rect(instance, value):
        rect.pos = instance.pos
        rect.size = instance.size

    widget.bind(pos=update_rect, size=update_rect)


class QRScannerAndroidApp(App):

    def build(self):
        self.title = "qrcodes_to_csv"
        if os.path.exists("icon.png"):
            self.icon = "icon.png"

        self.headers = [
            "CELLULE DETENTRICE",
            "DESIGNATION",
            "MARQUE OU CONSTRUCTEUR",
            "MODELE REFERENCE ( RA )",
            "NUMERO DE SERIE",
            "EMPLACEMENT",
            "VERIFICATION OBSERVATION",
        ]

        self.scanned_items = []
        self.cam_map = get_android_camera_labels()
        self.current_cam_index = next(iter(self.cam_map.values()), 0)
        self.camera_widget = None
        self.is_scanning = False
        self.camera_permission_granted = (platform != "android")

        self.app_dir = self.user_data_dir
        os.makedirs(self.app_dir, exist_ok=True)
        self.config_file = os.path.join(self.app_dir, "app_config.json")

        beep_ok_path = os.path.join(self.app_dir, "beep_ok.wav")
        beep_err_path = os.path.join(self.app_dir, "beep_err.wav")
        generate_beep_wav(beep_ok_path, freq=1050, duration_ms=140)
        generate_beep_wav(beep_err_path, freq=380, duration_ms=280)
        self.sound_ok = SoundLoader.load(beep_ok_path)
        self.sound_err = SoundLoader.load(beep_err_path)

        # --- CONTENEUR RACINE ---
        root_float = FloatLayout()

        with root_float.canvas.before:
            Color(0.05, 0.07, 0.10, 1)
            self.base_bg = Rectangle(pos=root_float.pos, size=root_float.size)

        self.bg_image = Image(
            source=self.get_initial_background(),
            allow_stretch=True,
            keep_ratio=True,
            size_hint=(None, None),
        )
        root_float.add_widget(self.bg_image)

        root_float.bind(size=self.update_bg_cover, pos=self.update_bg_cover)
        self.bg_image.bind(texture=self.update_bg_cover)
        root_float.bind(
            pos=lambda inst, v: setattr(self.base_bg, "pos", v),
            size=lambda inst, v: setattr(self.base_bg, "size", v),
        )

        overlay = BoxLayout(size_hint=(1, 1))
        add_card_background(overlay, rgba=(0.03, 0.05, 0.08, 0.45), radius=0)
        root_float.add_widget(overlay)

        # --- LAYOUT ADAPTATIF (Paysage / Portrait) avec marge basse de sécurité ---
        self.main_layout = BoxLayout(
            orientation="horizontal",
            padding=[10, 10, 10, 22],
            spacing=10,
            size_hint=(1, 1),
        )

        # Panneau Caméra
        self.left_panel = BoxLayout(
            orientation="vertical", size_hint=(0.42, 1), padding=10, spacing=8
        )
        add_card_background(self.left_panel, rgba=(0.08, 0.11, 0.16, 0.88), radius=14)

        cam_bar = BoxLayout(orientation="horizontal", size_hint=(1, None), height=46, spacing=6)
        cam_labels = list(self.cam_map.keys())
        self.cam_spinner = Spinner(
            text=cam_labels[0],
            values=cam_labels,
            size_hint_x=0.68,
            font_size="15sp",
            background_color=(0.18, 0.42, 0.68, 1),
            background_normal="",
        )
        self.cam_spinner.bind(text=self.on_camera_select)

        btn_bg = Button(
            text="Fond...",
            size_hint_x=0.32,
            font_size="15sp",
            background_color=(0.25, 0.30, 0.38, 1),
            background_normal="",
            bold=True,
        )
        btn_bg.bind(on_press=self.choose_background_image)

        cam_bar.add_widget(self.cam_spinner)
        cam_bar.add_widget(btn_bg)
        self.left_panel.add_widget(cam_bar)

        self.camera_container = BoxLayout(size_hint=(1, 1))
        self.left_panel.add_widget(self.camera_container)

        self.status_label = Label(
            text="En attente de l'autorisation caméra...",
            size_hint=(1, None),
            height=34,
            font_size="14sp",
            bold=True,
            color=(0.3, 0.85, 1, 1),
        )
        self.status_label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        self.left_panel.add_widget(self.status_label)

        # Panneau Historique & Export (agrandi)
        self.right_panel = BoxLayout(
            orientation="vertical", size_hint=(0.58, 1), padding=10, spacing=8
        )
        add_card_background(self.right_panel, rgba=(0.08, 0.11, 0.16, 0.88), radius=14)

        self.counter_label = Label(
            text="Éléments scannés : 0",
            size_hint=(1, None),
            height=32,
            font_size="18sp",
            bold=True,
        )
        self.right_panel.add_widget(self.counter_label)

        # Conteneur visuel pour bien délimiter le ScrollView
        scroll_wrapper = BoxLayout(size_hint=(1, 1), padding=6)
        add_card_background(scroll_wrapper, rgba=(0.04, 0.06, 0.10, 0.90), radius=10)

        scroll = ScrollView(
            size_hint=(1, 1),
            scroll_type=["bars", "content"],
            bar_width=16,
            bar_color=(0.35, 0.85, 1.0, 1.0),
            bar_inactive_color=(0.35, 0.85, 1.0, 0.5),
        )
        self.history_grid = GridLayout(
            cols=1, spacing=10, size_hint_y=None, padding=(4, 6)
        )
        self.history_grid.bind(minimum_height=self.history_grid.setter("height"))
        scroll.add_widget(self.history_grid)
        scroll_wrapper.add_widget(scroll)
        self.right_panel.add_widget(scroll_wrapper)

        # Zone d'observation globale compactée pour laisser de la place au ScrollView
        obs_box = BoxLayout(orientation="vertical", size_hint=(1, None), height=88, spacing=4)
        obs_lbl = Label(
            text="Observation globale (écrase la 7e colonne) :",
            size_hint=(1, None),
            height=24,
            font_size="14sp",
            bold=True,
            color=(0.85, 0.92, 1, 1),
            halign="left",
            valign="middle",
        )
        obs_lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        obs_box.add_widget(obs_lbl)

        self.obs_input = create_centered_input(
            hint_text="Saisir une observation globale (ou laisser vide)...",
            size_hint=(1, None),
            height=54,
            font_size="16sp",
            background_color=(0.15, 0.20, 0.28, 0.98),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.6, 0.68, 0.78, 1),
            cursor_color=(0.3, 0.85, 1, 1),
        )
        obs_box.add_widget(self.obs_input)
        self.right_panel.add_widget(obs_box)

        # Boutons d'action en bas
        btn_box = BoxLayout(orientation="horizontal", size_hint=(1, None), height=50, spacing=10)
        btn_clear = Button(
            text="Tout vider",
            size_hint_x=0.38,
            font_size="16sp",
            background_color=(0.82, 0.24, 0.24, 1),
            background_normal="",
            bold=True,
        )
        btn_clear.bind(on_press=self.clear_history)

        btn_export = Button(
            text="EXPORTER CSV",
            size_hint_x=0.62,
            font_size="16sp",
            background_color=(0.14, 0.68, 0.36, 1),
            background_normal="",
            bold=True,
        )
        btn_export.bind(on_press=self.export_csv)

        btn_box.add_widget(btn_clear)
        btn_box.add_widget(btn_export)
        self.right_panel.add_widget(btn_box)

        self.main_layout.add_widget(self.left_panel)
        self.main_layout.add_widget(self.right_panel)
        root_float.add_widget(self.main_layout)

        Window.bind(size=self.on_window_resize)
        self.on_window_resize(Window, Window.size)
        self.refresh_history_display()

        Clock.schedule_once(self.init_permissions_and_camera, 0.3)
        return root_float

    def on_window_resize(self, window, size):
        w, h = size
        if w >= h:
            self.main_layout.orientation = "horizontal"
            self.left_panel.size_hint = (0.42, 1)
            self.right_panel.size_hint = (0.58, 1)
        else:
            self.main_layout.orientation = "vertical"
            self.left_panel.size_hint = (1, 0.30)
            self.right_panel.size_hint = (1, 0.70)

    def init_permissions_and_camera(self, dt):
        if platform != "android":
            self.camera_permission_granted = True
            self.start_camera(self.current_cam_index)
            Clock.schedule_interval(self.scan_camera_frame, 0.25)
            return

        try:
            from android.permissions import Permission, check_permission, request_permissions

            def on_perms_result(permissions, grants):
                cam_ok = False
                for perm, grant in zip(permissions, grants):
                    if perm == Permission.CAMERA and grant:
                        cam_ok = True
                if cam_ok or check_permission(Permission.CAMERA):
                    self.camera_permission_granted = True
                    Clock.schedule_once(lambda d: self.start_camera(self.current_cam_index), 0.3)
                    Clock.schedule_interval(self.scan_camera_frame, 0.25)
                else:
                    Clock.schedule_once(
                        lambda d: self.set_status(
                            "Permission caméra refusée. Activez-la dans Paramètres.",
                            (1, 0.3, 0.3, 1),
                        )
                    )

            perms = [
                Permission.CAMERA,
                Permission.READ_EXTERNAL_STORAGE,
                Permission.WRITE_EXTERNAL_STORAGE,
            ]
            if check_permission(Permission.CAMERA):
                self.camera_permission_granted = True
                self.start_camera(self.current_cam_index)
                Clock.schedule_interval(self.scan_camera_frame, 0.25)
            else:
                request_permissions(perms, on_perms_result)
        except Exception as exc:
            self.set_status(f"Erreur init permissions: {exc}", (1, 0.3, 0.3, 1))

    def release_current_camera(self):
        if self.camera_widget is not None:
            try:
                self.camera_widget.play = False
                if hasattr(self.camera_widget, "_camera") and self.camera_widget._camera is not None:
                    self.camera_widget._camera.stop()
                    if hasattr(self.camera_widget._camera, "_android_camera") and self.camera_widget._camera._android_camera is not None:
                        self.camera_widget._camera._android_camera.release()
                        self.camera_widget._camera._android_camera = None
            except Exception as exc:
                print(f"Libération caméra: {exc}")
            self.camera_widget = None
        self.camera_container.clear_widgets()

    def start_camera(self, index):
        if not self.camera_permission_granted:
            self.set_status("Autorisation caméra requise avant démarrage.", (1, 0.7, 0.2, 1))
            return

        self.current_cam_index = index
        self.set_status(f"Ouverture de la caméra {index}...", (0.3, 0.85, 1, 1))
        self.release_current_camera()
        Clock.schedule_once(lambda dt: self._mount_camera_widget(index), 0.35)

    def _mount_camera_widget(self, index):
        for res in [(640, 480), (-1, -1)]:
            try:
                cam = Camera(
                    index=index,
                    resolution=res,
                    play=True,
                    allow_stretch=True,
                    keep_ratio=True,
                )
                self.camera_widget = cam
                self.camera_container.add_widget(cam)
                self.set_status(f"Caméra {index} active — Visez un QR code", (0.3, 0.85, 1, 1))
                return
            except Exception as exc:
                print(f"Échec caméra {index} en {res}: {exc}")
                self.release_current_camera()

        self.set_status(
            f"Impossible d'ouvrir la caméra {index} (occupée ou non supportée).",
            (1, 0.3, 0.3, 1),
        )

    def on_camera_select(self, spinner, text):
        idx = self.cam_map.get(text, 0)
        if idx != self.current_cam_index:
            self.start_camera(idx)

    def scan_camera_frame(self, dt):
        if self.camera_widget is None or not self.camera_widget.texture or self.is_scanning:
            return

        self.is_scanning = True
        try:
            tex = self.camera_widget.texture
            w, h = tex.size
            if w == 0 or h == 0:
                return

            pil_img = PILImage.frombytes(mode="RGBA", size=(w, h), data=tex.pixels)
            pil_img = pil_img.transpose(PILImage.FLIP_TOP_BOTTOM).convert("L")

            decoded_objects = zbar_decode(pil_img)
            for obj in decoded_objects:
                raw_text = obj.data.decode("utf-8", errors="replace").strip()
                if raw_text:
                    self.process_qr_data(raw_text)
                    break
        except Exception:
            pass
        finally:
            self.is_scanning = False

    def play_beep(self, success=True):
        snd = self.sound_ok if success else self.sound_err
        if snd:
            snd.stop()
            snd.play()

    def set_status(self, text, color):
        self.status_label.text = text
        self.status_label.color = color

    def process_qr_data(self, raw_data):
        if any(item["raw"] == raw_data for item in self.scanned_items):
            self.set_status("Déjà scanné (présentez le suivant)", (1, 0.8, 0.2, 1))
            return

        columns = [col.strip() for col in raw_data.split(";")]
        if len(columns) != 7:
            self.set_status(
                f"Format invalide ({len(columns)} colonnes au lieu de 7)", (1, 0.3, 0.3, 1)
            )
            self.play_beep(success=False)
            return

        self.scanned_items.append({"raw": raw_data, "cols": columns})
        self.play_beep(success=True)
        self.set_status(f"Ajouté : {columns[1]} ({columns[4]})", (0.2, 1, 0.4, 1))
        self.refresh_history_display()

    def refresh_history_display(self):
        self.history_grid.clear_widgets()
        count = len(self.scanned_items)
        self.counter_label.text = f"Éléments scannés : {count}"

        if count == 0:
            self.history_grid.add_widget(
                Label(
                    text="Aucun scan enregistré.",
                    font_size="16sp",
                    size_hint_y=None,
                    height=50,
                )
            )
            return

        for idx, item in enumerate(self.scanned_items):
            cols = item["cols"]
            row_box = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=84,
                padding=(10, 6),
                spacing=8,
            )
            add_card_background(row_box, rgba=(0.16, 0.22, 0.32, 0.96), radius=10)

            info_lbl = Label(
                text=f"[b]{idx + 1}. {cols[1]}[/b] ({cols[2]})\nS/N: {cols[4]} | Obs: [color=66ccff]{cols[6]}[/color]",
                markup=True,
                font_size="16sp",
                halign="left",
                valign="middle",
                size_hint_x=0.66,
            )
            info_lbl.bind(
                width=lambda inst, w: setattr(inst, "text_size", (w, None))
            )

            btn_edit = Button(
                text="Modif.",
                size_hint_x=0.20,
                font_size="15sp",
                background_color=(0.2, 0.5, 0.8, 1),
                background_normal="",
                bold=True,
            )
            btn_edit.bind(on_press=lambda inst, i=idx: self.open_edit_popup(i))

            btn_del = Button(
                text="X",
                size_hint_x=0.14,
                font_size="16sp",
                background_color=(0.8, 0.2, 0.2, 1),
                background_normal="",
                bold=True,
            )
            btn_del.bind(on_press=lambda inst, i=idx: self.delete_item(i))

            row_box.add_widget(info_lbl)
            row_box.add_widget(btn_edit)
            row_box.add_widget(btn_del)
            self.history_grid.add_widget(row_box)

    def delete_item(self, index):
        if 0 <= index < len(self.scanned_items):
            removed = self.scanned_items.pop(index)
            self.refresh_history_display()
            self.set_status(f"Supprimé : {removed['cols'][1]}", (1, 0.6, 0.2, 1))

    def open_edit_popup(self, index):
        item = self.scanned_items[index]
        cols = item["cols"]

        content = BoxLayout(orientation="vertical", padding=10, spacing=10)
        scroll = ScrollView(size_hint=(1, 1), bar_width=14)
        fields_grid = GridLayout(cols=1, spacing=10, size_hint_y=None)
        fields_grid.bind(minimum_height=fields_grid.setter("height"))

        inputs = []
        for h_idx, header in enumerate(self.headers):
            field_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=56, spacing=8)
            field_row.add_widget(
                Label(text=f"{header} :", size_hint_x=0.45, halign="left", font_size="13sp")
            )
            ti = create_centered_input(
                text=cols[h_idx],
                size_hint_x=0.55,
                font_size="16sp",
                background_color=(0.15, 0.20, 0.28, 0.98),
                foreground_color=(1, 1, 1, 1),
            )
            inputs.append(ti)
            field_row.add_widget(ti)
            fields_grid.add_widget(field_row)

        scroll.add_widget(fields_grid)
        content.add_widget(scroll)

        btn_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=50, spacing=10)
        btn_cancel = Button(
            text="Annuler",
            font_size="15sp",
            background_color=(0.5, 0.5, 0.5, 1),
            background_normal="",
        )
        btn_save = Button(
            text="Enregistrer",
            font_size="15sp",
            background_color=(0.14, 0.68, 0.36, 1),
            background_normal="",
            bold=True,
        )
        btn_row.add_widget(btn_cancel)
        btn_row.add_widget(btn_save)
        content.add_widget(btn_row)

        popup = Popup(
            title=f"Modifier la ligne #{index + 1}",
            content=content,
            size_hint=(0.92, 0.88),
        )

        def save_changes(inst):
            self.scanned_items[index]["cols"] = [ti.text.strip() for ti in inputs]
            self.refresh_history_display()
            self.set_status(f"Ligne #{index + 1} mise à jour.", (0.3, 0.85, 1, 1))
            popup.dismiss()

        btn_cancel.bind(on_press=popup.dismiss)
        btn_save.bind(on_press=save_changes)
        popup.open()

    def clear_history(self, instance):
        self.scanned_items.clear()
        self.obs_input.text = ""
        self.refresh_history_display()
        self.set_status("Historique vidé. Prêt pour de nouveaux scans.", (0.3, 0.85, 1, 1))

    def get_download_dir(self):
        if platform == "android":
            dl = "/storage/emulated/0/Download"
            if os.path.exists(dl):
                return dl
        return os.path.expanduser("~")

    def export_csv(self, instance):
        if not self.scanned_items:
            self.show_popup("Attention", "Aucun scan à exporter.")
            return

        request_storage_all_files_android11()

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"export_qrcodes_{timestamp}.csv"

        content = BoxLayout(orientation="vertical", padding=10, spacing=12)
        filechooser = FileChooserIconView(path=self.get_download_dir(), dirselect=True)
        content.add_widget(filechooser)

        name_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=62, spacing=10)
        name_row.add_widget(
            Label(text="Fichier :", size_hint_x=0.22, bold=True, font_size="15sp")
        )
        filename_input = create_centered_input(
            text=default_name,
            size_hint_x=0.78,
            font_size="17sp",
            background_color=(0.15, 0.20, 0.28, 0.98),
            foreground_color=(1, 1, 1, 1),
            cursor_color=(0.3, 0.85, 1, 1),
        )
        name_row.add_widget(filename_input)
        content.add_widget(name_row)

        btn_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=50, spacing=10)
        btn_cancel = Button(
            text="Annuler",
            font_size="15sp",
            background_color=(0.5, 0.5, 0.5, 1),
            background_normal="",
        )
        btn_save = Button(
            text="Enregistrer ici",
            font_size="15sp",
            background_color=(0.14, 0.68, 0.36, 1),
            background_normal="",
            bold=True,
        )
        btn_row.add_widget(btn_cancel)
        btn_row.add_widget(btn_save)
        content.add_widget(btn_row)

        popup = Popup(
            title="Choisir le dossier de sauvegarde (Download)",
            content=content,
            size_hint=(0.92, 0.88),
        )

        def confirm_save(inst):
            fname = filename_input.text.strip()
            if not fname:
                return
            if not fname.lower().endswith(".csv"):
                fname += ".csv"

            target_dir = filechooser.path
            if filechooser.selection and os.path.isdir(filechooser.selection[0]):
                target_dir = filechooser.selection[0]

            filepath = os.path.join(target_dir, fname)
            popup.dismiss()
            self._write_csv_file(filepath)

        btn_cancel.bind(on_press=popup.dismiss)
        btn_save.bind(on_press=confirm_save)
        popup.open()

    def _write_csv_file(self, filepath):
        custom_obs = self.obs_input.text.strip()
        try:
            with open(filepath, mode="w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(self.headers)
                for item in self.scanned_items:
                    row_to_write = list(item["cols"])
                    if custom_obs:
                        row_to_write[6] = custom_obs
                    writer.writerow(row_to_write)

            self.show_popup(
                "Export réussi",
                f"{len(self.scanned_items)} élément(s) exporté(s) vers :\n{filepath}",
            )
        except Exception as exc:
            self.show_popup("Erreur d'export", str(exc))

    def update_bg_cover(self, *args):
        if not self.bg_image.texture or not self.bg_image.parent:
            return
        win_w, win_h = self.bg_image.parent.size
        tex_w, tex_h = self.bg_image.texture.size
        if win_h == 0 or tex_h == 0:
            return
        win_ratio = win_w / float(win_h)
        tex_ratio = tex_w / float(tex_h)
        if win_ratio > tex_ratio:
            new_w = win_w
            new_h = win_w / tex_ratio
        else:
            new_h = win_h
            new_w = win_h * tex_ratio
        self.bg_image.size = (new_w, new_h)
        self.bg_image.center = self.bg_image.parent.center

    def get_initial_background(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    saved_bg = data.get("background", "")
                    if saved_bg and os.path.exists(saved_bg):
                        return saved_bg
            except Exception:
                pass
        for default_name in ("background.jpg", "background.png"):
            if os.path.exists(default_name):
                return default_name
        return ""

    def choose_background_image(self, instance):
        request_storage_all_files_android11()
        content = BoxLayout(orientation="vertical", padding=10, spacing=10)
        filechooser = FileChooserIconView(
            path=self.get_download_dir(),
            filters=["*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp"],
        )
        content.add_widget(filechooser)

        btn_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=48, spacing=10)
        btn_cancel = Button(
            text="Annuler",
            font_size="15sp",
            background_color=(0.5, 0.5, 0.5, 1),
            background_normal="",
        )
        btn_select = Button(
            text="Appliquer ce fond",
            font_size="15sp",
            background_color=(0.18, 0.42, 0.68, 1),
            background_normal="",
            bold=True,
        )
        btn_row.add_widget(btn_cancel)
        btn_row.add_widget(btn_select)
        content.add_widget(btn_row)

        popup = Popup(
            title="Choisir une image de fond",
            content=content,
            size_hint=(0.92, 0.88),
        )

        def on_select(inst):
            if filechooser.selection and os.path.isfile(filechooser.selection[0]):
                filepath = filechooser.selection[0]
                self.bg_image.source = filepath
                self.bg_image.reload()
                Clock.schedule_once(self.update_bg_cover, 0)
                try:
                    with open(self.config_file, "w", encoding="utf-8") as f:
                        json.dump({"background": filepath}, f, indent=2)
                except Exception:
                    pass
                popup.dismiss()

        btn_cancel.bind(on_press=popup.dismiss)
        btn_select.bind(on_press=on_select)
        popup.open()

    def show_popup(self, title, message):
        content = BoxLayout(orientation="vertical", padding=10, spacing=10)
        lbl = Label(text=message, halign="center", font_size="15sp")
        lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (w - 20, None)))
        content.add_widget(lbl)
        btn = Button(
            text="OK",
            size_hint=(1, 0.35),
            font_size="16sp",
            background_color=(0.18, 0.42, 0.68, 1),
            background_normal="",
            bold=True,
        )
        popup = Popup(title=title, content=content, size_hint=(0.78, 0.48))
        btn.bind(on_press=popup.dismiss)
        content.add_widget(btn)
        popup.open()

    def on_pause(self):
        self.release_current_camera()
        return True

    def on_resume(self):
        if self.camera_permission_granted:
            Clock.schedule_once(lambda dt: self.start_camera(self.current_cam_index), 0.4)


if __name__ == "__main__":
    QRScannerAndroidApp().run()
